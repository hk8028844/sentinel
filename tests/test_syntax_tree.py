import dataclasses
import pytest

from sentinel.dsl.policy_parser import PolicyParser
from sentinel.dsl.syntax_tree import (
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


# ---- Existing immutability and structure tests ------------------------------------------------

def test_rule_is_immutable():
    rule = Rule("rest", Not(HasAlert(None, ())), ActionSpec("Sleep", None))
    with pytest.raises(dataclasses.FrozenInstanceError):
        rule.name = "other"


def test_and_holds_both_sides():
    node = And(HasMark("flagged", "host"), Not(HasMark("removed", "host")))
    assert isinstance(node.right, Not)


def test_policy_keeps_rule_order():
    r1 = Rule("a", PhaseIs(1), ActionSpec("Sleep", None))
    r2 = Rule("b", PhaseIs(2), ActionSpec("Sleep", None))
    assert Policy((r1, r2)).rules == (r1, r2)


# ---- Syntax tree immutability, invariants and boundary cases ----------------------------------

@pytest.mark.parametrize("node", [
    ActionSpec("Sleep", None),
    ActionSpec("Analyse", "host"),
    ActionSpec("BlockTraffic", "subnet"),
    FieldTest("ports", ">=", 3),
    HasAlert(None, ()),
    HasAlert("host", (FieldTest("connections", ">", 5), FieldTest("port", "==", 22)), has_pid=True),
    HasMark("decoyed", "host"),
    CountCompare("subnet", ">=", 2),
    SubnetBlocked("subnet"),
    PhaseIs(0),
    And(HasAlert("host", ()), HasMark("flagged", "host")),
    Or(HasMark("flagged", "host"), HasMark("removed", "host")),
    Not(HasAlert(None, ())),
    Rule("rest", Not(HasAlert(None, ())), ActionSpec("Sleep", None)),
    Policy((Rule("rest", Not(HasAlert(None, ())), ActionSpec("Sleep", None)),), name="base"),
])
def test_ast_nodes_are_frozen_and_pass_check_rep(node):
    assert node._check_rep() is True
    first_field = dataclasses.fields(node)[0].name
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(node, first_field, getattr(node, first_field))


@pytest.mark.parametrize("node", [
    HasAlert("host", ()),
    HasMark("analysed", "host"),
    CountCompare("subnet", "==", 0),
    SubnetBlocked("subnet"),
    PhaseIs(1),
    And(PhaseIs(0), PhaseIs(1)),
    Or(PhaseIs(0), PhaseIs(1)),
    Not(PhaseIs(0)),
])
def test_every_condition_node_is_a_condition(node):
    assert isinstance(node, Condition)


@pytest.mark.parametrize("bad_action", ["", "Monitor", "Teleport", None, 5])
def test_action_spec_rejects_unknown_action(bad_action):
    with pytest.raises(ValueError):
        ActionSpec(bad_action, None)


@pytest.mark.parametrize("bad_target", ["", 5, "internet"])
def test_action_spec_rejects_bad_target(bad_target):
    with pytest.raises(ValueError):
        ActionSpec("Remove", bad_target)


def test_action_spec_sleep_rejects_a_target():
    with pytest.raises(ValueError):
        ActionSpec("Sleep", "host")


@pytest.mark.parametrize("action_name", [
    "DeployDecoy", "Analyse", "Remove", "Restore", "BlockTraffic", "AllowTraffic",
])
def test_action_spec_non_sleep_requires_target(action_name):
    with pytest.raises(ValueError):
        ActionSpec(action_name, None)


@pytest.mark.parametrize("field,op,value", [
    ("unknown", "==", 1),
    ("port", "!=", 22),
    ("ports", ">=", -1),
    ("connections", ">", True),
    ("port", "==", "22"),
])
def test_field_test_rejects_bad_inputs(field, op, value):
    with pytest.raises(ValueError):
        FieldTest(field, op, value)


def test_has_alert_rejects_bad_inputs():
    with pytest.raises(ValueError):
        HasAlert("", ())
    with pytest.raises(ValueError):
        HasAlert("subnet", ())
    with pytest.raises(ValueError):
        HasAlert("host", [FieldTest("port", "==", 22)])  # list, not tuple
    with pytest.raises(ValueError):
        HasAlert("host", ("port == 22",))
    with pytest.raises(ValueError):
        HasAlert("host", (), has_pid="yes")


@pytest.mark.parametrize("mark", ["", "compromised", None])
def test_has_mark_rejects_unknown_mark(mark):
    with pytest.raises(ValueError):
        HasMark(mark, "host")


def test_has_mark_rejects_non_host_target():
    with pytest.raises(ValueError):
        HasMark("flagged", "subnet")


@pytest.mark.parametrize("target,op,value", [
    ("host", ">=", 2),
    ("subnet", "!=", 2),
    ("subnet", ">=", -1),
    ("subnet", "==", True),
])
def test_count_compare_rejects_bad_inputs(target, op, value):
    with pytest.raises(ValueError):
        CountCompare(target, op, value)


@pytest.mark.parametrize("bad_subnet", ["", "host", None])
def test_subnet_blocked_rejects_bad_subnet(bad_subnet):
    with pytest.raises(ValueError):
        SubnetBlocked(bad_subnet)


@pytest.mark.parametrize("bad_phase", [-1, True, False, "1", 1.5])
def test_phase_is_rejects_bad_phase(bad_phase):
    with pytest.raises(ValueError):
        PhaseIs(bad_phase)


def test_boolean_nodes_reject_non_conditions():
    with pytest.raises(ValueError):
        And("a", PhaseIs(0))
    with pytest.raises(ValueError):
        Or(PhaseIs(0), None)
    with pytest.raises(ValueError):
        Not("x")


def test_rule_and_policy_reject_bad_inputs():
    valid_rule = Rule("rest", Not(HasAlert(None, ())), ActionSpec("Sleep", None))
    with pytest.raises(ValueError):
        Rule("", PhaseIs(0), ActionSpec("Sleep", None))
    with pytest.raises(ValueError):
        Rule("r", "not a condition", ActionSpec("Sleep", None))
    with pytest.raises(ValueError):
        Rule("r", PhaseIs(0), "Sleep")
    with pytest.raises(ValueError):
        Policy(())
    with pytest.raises(ValueError):
        Policy([valid_rule])  # list, not tuple
    with pytest.raises(ValueError):
        Policy((valid_rule, "not a rule"))


# ---- PolicyParser (FR-17) ---------------------------------------------------------------------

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
