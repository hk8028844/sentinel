"""Error recovery and semantic checks in the policy parser (FR-17).

parse_with_errors never raises for bad policy text: it returns every problem with its
line and column, so the main application keeps running. parse() is the strict form."""

import dataclasses

import pytest

from sentinel.dsl.SentinelVisitor import SentinelVisitor
from sentinel.dsl.policy_parser import (
    SEMANTIC, SYNTAX, ParseResult, PolicyIssue, PolicyParser, _AstBuilder,
)

GOOD = "rule a: when alert(host) do Analyse(host);\nrule b: when not alert() do Sleep;\n"


@pytest.fixture
def parser():
    return PolicyParser()


# ---- the visitor -----------------------------------------------------------------------------

def test_the_ast_is_built_by_an_antlr_visitor():
    assert issubclass(_AstBuilder, SentinelVisitor)


# ---- good text -------------------------------------------------------------------------------

def test_good_text_gives_a_policy_and_no_issues(parser):
    result = parser.parse_with_errors(GOOD, name="p")
    assert result.ok and result.issues == () and result.policy.name == "p"
    assert [r.name for r in result.policy.rules] == ["a", "b"]


def test_parse_and_parse_with_errors_agree_on_good_text(parser):
    assert parser.parse(GOOD, "p") == parser.parse_with_errors(GOOD, "p").policy


# ---- syntax errors: all of them, with positions -----------------------------------------------

THREE_BROKEN = "rule a when alert() do Sleep;\nrule b: when alert( do Sleep;\nrule c: when do Sleep;"


def test_every_syntax_error_is_reported_with_its_line(parser):
    result = parser.parse_with_errors(THREE_BROKEN)
    assert not result.ok and result.policy is None
    assert all(i.kind == SYNTAX for i in result.issues)
    assert [i.line for i in result.issues] == [1, 2, 3]
    assert (result.issues[0].line, result.issues[0].column) == (1, 7)


@pytest.mark.parametrize("text", ["", "   # only a comment\n", "@@@", "rule", "((((", "rule a: when alert() do Sleep; rule",
                                  "\x00\x01", "rule a: when alert(host do Remove(host);"])
def test_garbage_never_raises_from_parse_with_errors(parser, text):
    result = parser.parse_with_errors(text)
    assert not result.ok and result.policy is None and result.issues
    assert all(i.line >= 0 and i.column >= 0 and i.message for i in result.issues)


def test_lexer_errors_are_collected_too(parser):
    kinds = {i.kind for i in parser.parse_with_errors("@@@").issues}
    assert kinds == {SYNTAX}


# ---- semantic errors: located, collected, later rules still checked ---------------------------

def semantic(parser, text):
    result = parser.parse_with_errors(text)
    assert not result.ok and all(i.kind == SEMANTIC for i in result.issues)
    return result.issues


def test_duplicate_rule_names_are_rejected_at_the_second_rule(parser):
    (issue,) = semantic(parser, "rule a: when alert() do Sleep;\nrule a: when not alert() do Sleep;")
    assert (issue.line, issue.column) == (2, 5) and "duplicate" in issue.message


def test_a_host_action_needs_a_condition_that_binds_host(parser):
    (issue,) = semantic(parser, "rule a: when phase(1) do Remove(host);")
    assert issue.line == 1 and "mentions host" in issue.message


@pytest.mark.parametrize("ok", [
    "rule a: when alert(host) do Remove(host);",
    "rule a: when flagged(host) and phase(1) do Restore(host);",
    "rule a: when not decoyed(host) do DeployDecoy(host);",
    "rule a: when phase(1) do BlockTraffic(subnet);",   # subnet actions need no host
    "rule a: when phase(1) do Sleep;",
])
def test_valid_host_binding_is_accepted(parser, ok):
    assert parser.parse_with_errors(ok).ok


@pytest.mark.parametrize("phase,ok", [(0, True), (1, True), (2, True), (3, False), (7, False)])
def test_phase_boundaries(parser, phase, ok):
    assert parser.parse_with_errors(f"rule a: when phase({phase}) do Sleep;").ok is ok


def test_all_semantic_problems_are_found_in_one_pass(parser):
    text = (
        "rule a: when alert(host) do Sleep;\n"
        "rule b: when phase(7) do Sleep;\n"
        "rule c: when phase(1) do Remove(host);\n"
        "rule d: when alert(host) do Sleep(host);\n"
    )
    issues = semantic(parser, text)
    assert [i.line for i in issues] == [2, 3, 4]


def test_semantic_errors_inside_a_parenthesised_condition_are_located(parser):
    issues = semantic(parser, "rule a: when (alert(host) or flagged_count(subnet)) do Sleep;")
    assert issues[0].line == 1 and issues[0].column > 20


# ---- parse() is the strict form --------------------------------------------------------------

def test_parse_raises_syntax_error_for_the_first_syntax_problem(parser):
    with pytest.raises(SyntaxError, match=r"^line 1, column 7: .*\(and 2 more problems\)$"):
        parser.parse(THREE_BROKEN)


def test_parse_raises_value_error_with_a_position_for_semantic_problems(parser):
    with pytest.raises(ValueError, match=r"^line 2, column \d+: phase must be 0, 1 or 2$"):
        parser.parse("rule a: when alert() do Sleep;\nrule b: when phase(9) do Sleep;")


def test_parse_message_for_a_single_problem_has_no_suffix(parser):
    with pytest.raises(ValueError) as info:
        parser.parse("rule a: when phase(9) do Sleep;")
    assert "more problem" not in str(info.value)


@pytest.mark.parametrize("bad", [None, 5, b"rule"])
def test_non_string_input_is_a_programming_error_not_an_issue(parser, bad):
    with pytest.raises(ValueError):
        parser.parse_with_errors(bad)
    with pytest.raises(ValueError):
        parser.parse_with_errors("rule a: when alert() do Sleep;", name=bad)


# ---- files -----------------------------------------------------------------------------------

def test_file_with_errors_returns_issues_and_names_the_policy_after_the_file(parser, tmp_path):
    good = tmp_path / "lancer.policy"
    good.write_text(GOOD, encoding="utf-8")
    assert parser.parse_file_with_errors(good).policy.name == "lancer"
    bad = tmp_path / "broken.policy"
    bad.write_text(THREE_BROKEN, encoding="utf-8")
    assert len(parser.parse_file_with_errors(bad).issues) == 3


def test_missing_file_is_an_os_error_not_an_issue(parser, tmp_path):
    with pytest.raises(OSError):
        parser.parse_file_with_errors(tmp_path / "nope.policy")


# ---- PolicyIssue and ParseResult invariants --------------------------------------------------

@pytest.mark.parametrize("kind,line,column,message", [
    ("other", 1, 0, "x"), ("syntax", -1, 0, "x"), ("syntax", 1, -1, "x"),
    ("syntax", True, 0, "x"), ("syntax", 1, 0, ""), ("syntax", 1, 0, None),
])
def test_policy_issue_rejects_bad_fields(kind, line, column, message):
    with pytest.raises(ValueError):
        PolicyIssue(kind, line, column, message)


def test_policy_issue_text_starts_with_line_and_column():
    assert str(PolicyIssue(SYNTAX, 3, 4, "boom")) == "line 3, column 4: boom"


def test_parse_result_invariant(parser):
    policy = parser.parse(GOOD)
    issue = PolicyIssue(SYNTAX, 1, 0, "x")
    assert ParseResult(policy).ok and not ParseResult(None, (issue,)).ok
    for bad in [lambda: ParseResult(None), lambda: ParseResult(policy, (issue,)),
                lambda: ParseResult(None, [issue]), lambda: ParseResult(None, ("x",))]:
        with pytest.raises(ValueError):
            bad()


def test_results_and_issues_are_immutable(parser):
    result = parser.parse_with_errors("@@@")
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.policy = None
    with pytest.raises(TypeError):
        result.issues[0] = result.issues[0]
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.issues[0].line = 9
