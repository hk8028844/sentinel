"""PolicyParser: parses Sentinel DSL text into an immutable Policy syntax tree."""

from __future__ import annotations

from pathlib import Path
from typing import Union

from antlr4 import CommonTokenStream, InputStream
from antlr4.error.ErrorListener import ErrorListener

from sentinel.dsl.SentinelLexer import SentinelLexer
from sentinel.dsl.SentinelParser import SentinelParser
from sentinel.dsl.syntax_tree import (
    MARKS,
    ActionSpec,
    And,
    Condition,
    CountCompare,
    FieldTest,
    HasAlert,
    HasMark,
    Not,
    Or,
    PhaseIs,
    Policy,
    Rule,
    SubnetBlocked,
)


class _RaiseOnError(ErrorListener):
    """ANTLR error listener that raises SyntaxError with line and column (FR-17)."""

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e) -> None:
        raise SyntaxError(f"line {line}, column {column}: {msg}")


def _build_condition(ctx: SentinelParser.ConditionContext) -> Condition:
    if ctx.condition_exp() is not None:
        return _build_condition_exp(ctx.condition_exp())
    children = ctx.condition()
    if len(children) == 2:
        op = ctx.getChild(1).getText()
        left = _build_condition(children[0])
        right = _build_condition(children[1])
        return And(left, right) if op == "and" else Or(left, right)
    if len(children) == 1:
        if ctx.getChild(0).getText() == "not":
            return Not(_build_condition(children[0]))
        return _build_condition(children[0])
    raise ValueError(f"unrecognized condition syntax: {ctx.getText()!r}")


def _build_condition_exp(ctx: SentinelParser.Condition_expContext) -> Condition:
    fn = ctx.function()
    func_name = fn.func_name().getText()
    params = list(fn.parameters().parameter()) if fn.parameters() is not None else []
    comp = ctx.comparator()

    if func_name == "alert":
        if comp is not None:
            raise ValueError("alert() cannot be followed by a comparator")
        return _build_alert(params)

    if comp is not None and func_name != "flagged_count":
        raise ValueError(f"{func_name}() cannot be followed by a comparator")

    if func_name in MARKS:
        if len(params) != 1 or params[0].network_param() is None:
            raise ValueError(f"{func_name}() requires one target parameter")
        return HasMark(func_name, params[0].network_param().getText())

    if func_name == "flagged_count":
        if len(params) != 1 or params[0].network_param() is None or comp is None:
            raise ValueError("flagged_count() requires (subnet) and a comparator")
        return CountCompare(
            params[0].network_param().getText(),
            comp.OP().getText(),
            int(comp.INT().getText()),
        )

    if func_name == "blocked":
        if len(params) != 1 or params[0].network_param() is None:
            raise ValueError("blocked() requires one subnet parameter")
        return SubnetBlocked(params[0].network_param().getText())

    if func_name == "phase":
        if len(params) != 1 or params[0].INT() is None:
            raise ValueError("phase() requires one integer parameter")
        return PhaseIs(int(params[0].INT().getText()))

    raise ValueError(f"unknown condition function {func_name!r}")


def _build_alert(params: list[SentinelParser.ParameterContext]) -> HasAlert:
    if not params:
        return HasAlert(None, ())
    if params[0].network_param() is None:
        raise ValueError("alert() parameters must start with host")
    host = params[0].network_param().getText()
    has_pid = False
    tests: list[FieldTest] = []
    for p in params[1:]:
        if p.getText() == "has_pid":
            if has_pid:
                raise ValueError("duplicate has_pid in alert()")
            has_pid = True
        elif p.field() is not None and p.comparator() is not None:
            comp = p.comparator()
            tests.append(
                FieldTest(
                    p.field().getText(),
                    comp.OP().getText(),
                    int(comp.INT().getText()),
                )
            )
        else:
            raise ValueError(f"invalid alert() parameter {p.getText()!r}")
    return HasAlert(host, tuple(tests), has_pid=has_pid)


def _build_action(ctx: SentinelParser.ActionContext) -> ActionSpec:
    name = ctx.action_name().getText()
    target = ctx.network_param().getText() if ctx.network_param() is not None else None
    return ActionSpec(name, target)


def _build_rule(ctx: SentinelParser.PolicyContext) -> Rule:
    return Rule(
        name=ctx.NAME().getText(),
        condition=_build_condition(ctx.condition()),
        action=_build_action(ctx.action()),
    )


class PolicyParser:
    """Parses Sentinel DSL rules into an immutable Policy AST.

    Abstraction function:
        AF() is a stateless parser mapping Sentinel DSL source text to a Policy syntax tree.

    Rep invariant: none (the parser holds no mutable state).

    Representation exposure: none.
    """

    def _check_rep(self) -> bool:
        """Checks the rep invariant. Returns True so it can be used with assert."""
        return True

    def parse(self, text: str, name: str = "") -> Policy:
        """Parses DSL source text into an immutable Policy AST.

        Requires: text is a string and name is a string.
        Ensures: returns a Policy containing the parsed Rules in source order; never
        mutates external state.

        Args:
            text: The Sentinel DSL policy text.
            name: Optional name for the resulting Policy.

        Returns:
            An immutable Policy syntax tree.

        Raises:
            ValueError: if text or name is not a string, or if a rule uses invalid
                arguments for a condition or action.
            SyntaxError: if text has a lexical or grammar error (includes line and column).
        """
        assert self._check_rep()
        if not isinstance(text, str):
            raise ValueError("text must be a string")
        if not isinstance(name, str):
            raise ValueError("name must be a string")

        listener = _RaiseOnError()
        lexer = SentinelLexer(InputStream(text))
        lexer.removeErrorListeners()
        lexer.addErrorListener(listener)

        parser = SentinelParser(CommonTokenStream(lexer))
        parser.removeErrorListeners()
        parser.addErrorListener(listener)

        tree = parser.root()
        rules = tuple(_build_rule(p) for p in tree.policy())
        policy = Policy(rules=rules, name=name)
        assert self._check_rep()
        return policy

    def parse_file(self, path: Union[str, Path]) -> Policy:
        """Reads a UTF-8 policy file and parses it into a Policy AST.

        Requires: path is a str or Path pointing to a readable UTF-8 policy file.
        Ensures: returns a Policy named after the file stem with its rules in file order.

        Args:
            path: Path to the policy file.

        Returns:
            An immutable Policy syntax tree.

        Raises:
            ValueError: if path is invalid or rules have invalid arguments.
            OSError: if the file cannot be read.
            SyntaxError: if the file has a syntax error (with line and column).
        """
        assert self._check_rep()
        if not isinstance(path, (str, Path)):
            raise ValueError("path must be a string or Path")
        file_path = Path(path)
        result = self.parse(file_path.read_text(encoding="utf-8"), name=file_path.stem)
        assert self._check_rep()
        return result
