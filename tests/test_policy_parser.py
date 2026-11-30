import pytest

from sentinel.dsl.policy_parser import PolicyParser
from sentinel.dsl.syntax_tree import (
    ActionSpec,
    And,
    CountCompare,
    FieldTest,
    HasAlert,
    HasMark,
    Not,
    Or,
    PhaseIs,
    Rule,
    SubnetBlocked,
)

ALL_TEN_RULES = """
# Assignment 2 defender rules
rule decoy_first: when not decoyed(host) do DeployDecoy(host);
rule analyse_new: when alert(host) and not analysed(host) do Analyse(host);
rule analyse_probe: when alert(host, ports >= 3) do Analyse(host);
rule remove_flood: when alert(host, connections > 5, port == 22) do Remove(host);
rule remove_flagged: when flagged(host) and not removed(host) do Remove(host);
rule restore_pid: when alert(host, has_pid) and flagged(host) do Restore(host);
rule restore_again: when flagged(host) and removed(host) do Restore(host);
rule block_spread: when flagged_count(subnet) >= 2 and not phase(1) do BlockTraffic(subnet);
rule allow_clear: when blocked(subnet) and flagged_count(subnet) == 0 do AllowTraffic(subnet);
rule rest: when not alert() do Sleep;
"""


def test_parser_builds_exact_ast_for_each_of_the_ten_rules():
    policy = PolicyParser().parse(ALL_TEN_RULES, name="assignment2")
    assert policy.name == "assignment2"
    assert policy.rules == (
        Rule("decoy_first", Not(HasMark("decoyed", "host")), ActionSpec("DeployDecoy", "host")),
        Rule(
            "analyse_new",
            And(HasAlert("host", ()), Not(HasMark("analysed", "host"))),
            ActionSpec("Analyse", "host"),
        ),
        Rule(
            "analyse_probe",
            HasAlert("host", (FieldTest("ports", ">=", 3),)),
            ActionSpec("Analyse", "host"),
        ),
        Rule(
            "remove_flood",
            HasAlert("host", (FieldTest("connections", ">", 5), FieldTest("port", "==", 22))),
            ActionSpec("Remove", "host"),
        ),
        Rule(
            "remove_flagged",
            And(HasMark("flagged", "host"), Not(HasMark("removed", "host"))),
            ActionSpec("Remove", "host"),
        ),
        Rule(
            "restore_pid",
            And(HasAlert("host", (), has_pid=True), HasMark("flagged", "host")),
            ActionSpec("Restore", "host"),
        ),
        Rule(
            "restore_again",
            And(HasMark("flagged", "host"), HasMark("removed", "host")),
            ActionSpec("Restore", "host"),
        ),
        Rule(
            "block_spread",
            And(CountCompare("subnet", ">=", 2), Not(PhaseIs(1))),
            ActionSpec("BlockTraffic", "subnet"),
        ),
        Rule(
            "allow_clear",
            And(SubnetBlocked("subnet"), CountCompare("subnet", "==", 0)),
            ActionSpec("AllowTraffic", "subnet"),
        ),
        Rule("rest", Not(HasAlert(None, ())), ActionSpec("Sleep", None)),
    )


def test_parser_respects_operator_precedence_and_parentheses():
    parser = PolicyParser()
    flat = parser.parse("rule p: when alert(host) or flagged(host) and not removed(host) do Remove(host);")
    assert flat.rules[0].condition == Or(
        HasAlert("host", ()),
        And(HasMark("flagged", "host"), Not(HasMark("removed", "host"))),
    )
    grouped = parser.parse("rule g: when (alert(host) or flagged(host)) and not removed(host) do Remove(host);")
    assert grouped.rules[0].condition == And(
        Or(HasAlert("host", ()), HasMark("flagged", "host")),
        Not(HasMark("removed", "host")),
    )


def test_parse_file_uses_stem_as_policy_name(tmp_path):
    policy_file = tmp_path / "lancer.policy"
    policy_file.write_text("rule rest: when not alert() do Sleep;\n", encoding="utf-8")
    policy = PolicyParser().parse_file(policy_file)
    assert policy.name == "lancer"
    assert policy.rules == (Rule("rest", Not(HasAlert(None, ())), ActionSpec("Sleep", None)),)


@pytest.mark.parametrize("bad_text", [
    "",
    "   # only comment\n",
    "rule a: when alert() do Sleep",
    "rule a: when do Sleep;",
    "rule a: alert() do Sleep;",
    "rule a: when alert(host do Remove(host);",
    "when alert() do Sleep;",
    "rule g: when (alert(host) or ) and not removed(host) do Remove(host);",
])
def test_parser_reports_syntax_errors_with_line_and_column(bad_text):
    with pytest.raises(SyntaxError, match=r"line \d+, column \d+"):
        PolicyParser().parse(bad_text)


@pytest.mark.parametrize("bad_semantics", [
    "rule a: when flagged_count(subnet) do Sleep;",      # missing comparator
    "rule a: when phase() do Sleep;",                     # missing int
    "rule a: when alert(host) >= 1 do Sleep;",            # comparator on alert
    "rule a: when flagged() do Sleep;",                   # missing host
    "rule a: when blocked(host) do Sleep;",               # wrong target kind
    "rule a: when alert() do Sleep(host);",               # Sleep with target
    "rule a: when alert() do Remove;",                    # Remove without target
])
def test_parser_rejects_malformed_condition_or_action_arguments(bad_semantics):
    with pytest.raises(ValueError):
        PolicyParser().parse(bad_semantics)


def test_parser_rejects_non_string_input():
    with pytest.raises(ValueError):
        PolicyParser().parse(None)
    with pytest.raises(ValueError):
        PolicyParser().parse_file(123)
