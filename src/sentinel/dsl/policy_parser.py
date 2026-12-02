"""PolicyParser: parses Sentinel DSL text into an immutable Policy syntax tree.

The tree is built by an ANTLR visitor (_AstBuilder, a subclass of the generated
SentinelVisitor). Problems are collected, not thrown one at a time: parse_with_errors
reports every syntax error, or every semantic error, in one pass and never raises for
bad policy text, so the main application can keep running. parse() is the strict form
that raises on the first problem.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Union

from antlr4 import CommonTokenStream, InputStream
from antlr4.error.ErrorListener import ErrorListener

from sentinel.dsl.SentinelLexer import SentinelLexer
from sentinel.dsl.SentinelParser import SentinelParser
from sentinel.dsl.SentinelVisitor import SentinelVisitor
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
    condition_uses_host,
)

SYNTAX = "syntax"
SEMANTIC = "semantic"
KINDS = (SYNTAX, SEMANTIC)


@dataclass(frozen=True)
class PolicyIssue:
    """One problem found in policy text, with its position.

    Abstraction function:
        AF(kind, line, column, message) is a problem of the given kind ('syntax' for text
        that is not in the grammar, 'semantic' for text that parses but means nothing),
        found at `line` (counted from 1) and `column` (counted from 0) of the policy text.

    Rep invariant:
      - kind is one of KINDS.
      - line and column are integers >= 0 (not bools).
      - message is a non-empty string.

    Representation exposure: none. All fields are immutable and the dataclass is frozen.
    """

    kind: str
    line: int
    column: int
    message: str

    def _rep_error(self) -> Optional[str]:
        """The first broken rep-invariant clause as text, or None if the rep is sound."""
        if self.kind not in KINDS:
            return f"kind must be one of {KINDS}"
        for name, value in (("line", self.line), ("column", self.column)):
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                return f"{name} must be an integer >= 0"
        if not isinstance(self.message, str) or not self.message:
            return "message must be a non-empty string"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        problem = self._rep_error()
        assert problem is None, f"PolicyIssue rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Rejects an issue that breaks the rep invariant.

        Requires: nothing about the arguments (they are checked here).
        Ensures: the new issue satisfies the rep invariant.

        Raises:
            ValueError: if any field breaks the rep invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()

    def __str__(self) -> str:
        return f"line {self.line}, column {self.column}: {self.message}"


@dataclass(frozen=True)
class ParseResult:
    """The outcome of parsing policy text: a Policy, or the list of problems.

    Abstraction function:
        AF(policy, issues) is 'the text was a good policy' when issues is empty (and
        `policy` is that policy), or 'the text had these problems' otherwise (and there
        is no policy).

    Rep invariant:
      - issues is a tuple of PolicyIssue.
      - policy is a Policy exactly when issues is empty, and None otherwise.

    Representation exposure: none. The fields are an immutable Policy (or None) and a
    tuple of immutable issues; the dataclass is frozen.
    """

    policy: Optional[Policy]
    issues: tuple[PolicyIssue, ...] = ()

    def _rep_error(self) -> Optional[str]:
        """The first broken rep-invariant clause as text, or None if the rep is sound."""
        if not isinstance(self.issues, tuple) or not all(
            isinstance(i, PolicyIssue) for i in self.issues
        ):
            return "issues must be a tuple of PolicyIssue"
        if self.issues and self.policy is not None:
            return "a result with issues cannot hold a policy"
        if not self.issues and not isinstance(self.policy, Policy):
            return "a result without issues must hold a Policy"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        problem = self._rep_error()
        assert problem is None, f"ParseResult rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Rejects a result that breaks the rep invariant.

        Requires: nothing about the arguments (they are checked here).
        Ensures: the new result satisfies the rep invariant.

        Raises:
            ValueError: if the fields break the rep invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()

    @property
    def ok(self) -> bool:
        """True when the text parsed into a Policy with no problems.

        Requires: nothing.
        Ensures: the result is True exactly when issues is empty (and so policy is set).

        Returns:
            Whether parsing succeeded.
        """
        assert self._check_rep()
        result = not self.issues
        assert self._check_rep()
        return result


class _CollectingListener(ErrorListener):
    """ANTLR error listener that records every syntax error instead of raising (FR-17).

    ANTLR's own error recovery then carries on, so one pass finds all the errors.
    """

    def __init__(self, issues: list[PolicyIssue]) -> None:
        super().__init__()
        self._issues = issues

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e) -> None:
        self._issues.append(PolicyIssue(SYNTAX, max(line, 0), max(column, 0), msg))


class _SemanticError(Exception):
    """Internal: a rule parsed but means nothing. Carries the context to locate it."""

    def __init__(self, ctx, message: str) -> None:
        super().__init__(message)
        self.ctx = ctx
        self.message = message


def _make(ctx, factory: Callable, *args, **kwargs):
    """Builds an AST node, turning a rep-invariant ValueError into a located error."""
    try:
        return factory(*args, **kwargs)
    except ValueError as exc:
        raise _SemanticError(ctx, str(exc)) from exc


class _AstBuilder(SentinelVisitor):
    """Builds the Policy syntax tree from a parse tree, rule by rule.

    A rule with a semantic problem is reported and skipped, so later rules are still
    checked. Duplicate rule names and host actions with nothing to bind `host` to are
    semantic problems.
    """

    def __init__(self) -> None:
        self.issues: list[PolicyIssue] = []

    def visitRoot(self, ctx: SentinelParser.RootContext) -> tuple[Rule, ...]:
        rules: list[Rule] = []
        names: set[str] = set()
        for policy_ctx in ctx.policy():
            try:
                rule = self.visitPolicy(policy_ctx)
                if rule.name in names:
                    raise _SemanticError(policy_ctx.NAME(), f"duplicate rule name {rule.name!r}")
            except _SemanticError as err:
                token = err.ctx.start if hasattr(err.ctx, "start") else err.ctx.symbol
                self.issues.append(PolicyIssue(SEMANTIC, token.line, token.column, err.message))
                continue
            names.add(rule.name)
            rules.append(rule)
        return tuple(rules)

    def visitPolicy(self, ctx: SentinelParser.PolicyContext) -> Rule:
        condition = self.visitCondition(ctx.condition())
        action = self.visitAction(ctx.action())
        if action.target == "host" and not condition_uses_host(condition):
            raise _SemanticError(
                ctx.action(),
                f"{action.action}(host) needs a condition that mentions host "
                "(alert(host), flagged(host), ...); otherwise it would always act on "
                "the first host",
            )
        return _make(ctx, Rule, ctx.NAME().getText(), condition, action)

    def visitCondition(self, ctx: SentinelParser.ConditionContext) -> Condition:
        if ctx.condition_exp() is not None:
            return self.visitCondition_exp(ctx.condition_exp())
        children = ctx.condition()
        if len(children) == 2:
            left = self.visitCondition(children[0])
            right = self.visitCondition(children[1])
            node = And if ctx.getChild(1).getText() == "and" else Or
            return _make(ctx, node, left, right)
        if ctx.getChild(0).getText() == "not":
            return _make(ctx, Not, self.visitCondition(children[0]))
        return self.visitCondition(children[0])  # '(' condition ')'

    def visitCondition_exp(self, ctx: SentinelParser.Condition_expContext) -> Condition:
        fn = ctx.function()
        name = fn.func_name().getText()
        params = list(fn.parameters().parameter()) if fn.parameters() is not None else []
        comp = ctx.comparator()
        if name == "alert":
            if comp is not None:
                raise _SemanticError(ctx, "alert() cannot be followed by a comparator")
            return self._alert(ctx, params)
        if comp is not None and name != "flagged_count":
            raise _SemanticError(ctx, f"{name}() cannot be followed by a comparator")
        if name in MARKS:
            return _make(ctx, HasMark, name, self._target(ctx, name, params))
        if name == "flagged_count":
            if comp is None:
                raise _SemanticError(ctx, "flagged_count() needs a comparator, e.g. >= 2")
            return _make(
                ctx, CountCompare,
                self._target(ctx, name, params), comp.OP().getText(), int(comp.INT().getText()),
            )
        if name == "blocked":
            return _make(ctx, SubnetBlocked, self._target(ctx, name, params))
        if name == "phase":
            if len(params) != 1 or params[0].INT() is None:
                raise _SemanticError(ctx, "phase() needs one integer parameter")
            return _make(ctx, PhaseIs, int(params[0].INT().getText()))
        raise _SemanticError(ctx, f"unknown condition function {name!r}")

    def _target(self, ctx, name: str, params: list) -> str:
        if len(params) != 1 or params[0].network_param() is None:
            raise _SemanticError(ctx, f"{name}() needs exactly one host or subnet parameter")
        return params[0].network_param().getText()

    def _alert(self, ctx, params: list) -> HasAlert:
        if not params:
            return _make(ctx, HasAlert, None, ())
        if params[0].network_param() is None:
            raise _SemanticError(ctx, "alert() parameters must start with host")
        has_pid = False
        tests: list[FieldTest] = []
        for p in params[1:]:
            if p.getText() == "has_pid":
                if has_pid:
                    raise _SemanticError(p, "duplicate has_pid in alert()")
                has_pid = True
            elif p.field() is not None and p.comparator() is not None:
                comp = p.comparator()
                tests.append(
                    _make(p, FieldTest, p.field().getText(), comp.OP().getText(),
                          int(comp.INT().getText()))
                )
            else:
                raise _SemanticError(p, f"invalid alert() parameter {p.getText()!r}")
        return _make(ctx, HasAlert, params[0].network_param().getText(), tuple(tests), has_pid)

    def visitAction(self, ctx: SentinelParser.ActionContext) -> ActionSpec:
        target = ctx.network_param().getText() if ctx.network_param() is not None else None
        return _make(ctx, ActionSpec, ctx.action_name().getText(), target)


class PolicyParser:
    """Parses Sentinel DSL rules into an immutable Policy AST.

    Abstraction function:
        AF() is a stateless parser mapping Sentinel DSL source text to a ParseResult
        (a Policy, or every problem found in the text).

    Rep invariant: none (the parser holds no state, so it can be shared by threads).

    Representation exposure: none.
    """

    def _check_rep(self) -> bool:
        """Checks the rep invariant. Returns True so it can be used with assert."""
        return True

    def parse_with_errors(self, text: str, name: str = "") -> ParseResult:
        """Parses DSL text and reports every problem instead of raising.

        Requires: text is a string and name is a string.
        Ensures: the result holds a Policy with the rules in source order when the text
        is good, and otherwise holds no policy and every problem found: all the syntax
        errors if there are any, else all the semantic errors. Never raises for bad
        policy text. Nothing outside the call is changed.

        Args:
            text: The Sentinel DSL policy text.
            name: Optional name for the resulting Policy.

        Returns:
            A ParseResult with the Policy or the issues.

        Raises:
            ValueError: if text or name is not a string (a programming error, not a
                problem in the policy).
        """
        assert self._check_rep()
        if not isinstance(text, str):
            raise ValueError("text must be a string")
        if not isinstance(name, str):
            raise ValueError("name must be a string")
        issues: list[PolicyIssue] = []
        listener = _CollectingListener(issues)
        lexer = SentinelLexer(InputStream(text))
        lexer.removeErrorListeners()
        lexer.addErrorListener(listener)
        parser = SentinelParser(CommonTokenStream(lexer))
        parser.removeErrorListeners()
        parser.addErrorListener(listener)
        tree = parser.root()
        if issues:
            result = ParseResult(None, tuple(issues))
        else:
            builder = _AstBuilder()
            rules = builder.visit(tree)
            if builder.issues:
                result = ParseResult(None, tuple(builder.issues))
            else:
                result = ParseResult(Policy(rules=rules, name=name), ())
        assert self._check_rep()
        return result

    def parse(self, text: str, name: str = "") -> Policy:
        """Parses DSL source text into an immutable Policy AST, raising on any problem.

        Requires: text is a string and name is a string.
        Ensures: returns a Policy containing the parsed Rules in source order; never
        mutates external state.

        Args:
            text: The Sentinel DSL policy text.
            name: Optional name for the resulting Policy.

        Returns:
            An immutable Policy syntax tree.

        Raises:
            ValueError: if text or name is not a string, or if a rule is meaningless
                (the message starts with its line and column).
            SyntaxError: if text has a lexical or grammar error (the message starts with
                line and column).
        """
        result = self.parse_with_errors(text, name)
        if result.ok:
            return result.policy
        first = result.issues[0]
        more = len(result.issues) - 1
        message = str(first) + (f" (and {more} more problem{'s' if more > 1 else ''})" if more else "")
        raise (SyntaxError if first.kind == SYNTAX else ValueError)(message)

    def parse_file_with_errors(self, path: Union[str, Path]) -> ParseResult:
        """Reads a UTF-8 policy file and parses it, reporting every problem.

        Requires: path is a str or Path pointing to a readable UTF-8 policy file.
        Ensures: as parse_with_errors, with the policy named after the file stem.

        Args:
            path: Path to the policy file.

        Returns:
            A ParseResult with the Policy or the issues.

        Raises:
            ValueError: if path is not a str or Path.
            OSError: if the file cannot be read.
        """
        assert self._check_rep()
        if not isinstance(path, (str, Path)):
            raise ValueError("path must be a string or Path")
        file_path = Path(path)
        result = self.parse_with_errors(file_path.read_text(encoding="utf-8"), name=file_path.stem)
        assert self._check_rep()
        return result

    def parse_file(self, path: Union[str, Path]) -> Policy:
        """Reads a UTF-8 policy file and parses it into a Policy AST, raising on a problem.

        Requires: path is a str or Path pointing to a readable UTF-8 policy file.
        Ensures: returns a Policy named after the file stem with its rules in file order.

        Args:
            path: Path to the policy file.

        Returns:
            An immutable Policy syntax tree.

        Raises:
            ValueError: if path is invalid or a rule is meaningless.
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
