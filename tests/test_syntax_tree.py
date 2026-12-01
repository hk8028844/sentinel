import dataclasses
import pytest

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


@pytest.mark.parametrize("bad_phase", [-1, 3, 99, True, False, "1", 1.5])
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


# ---- recursive helpers ------------------------------------------------------------------------

from sentinel.dsl.syntax_tree import condition_uses_host, condition_uses_subnet  # noqa: E402


def _deep(leaf, depth):
    node = leaf
    for i in range(depth):
        node = Not(node) if i % 3 == 0 else And(node, PhaseIs(0)) if i % 3 == 1 else Or(PhaseIs(1), node)
    return node


@pytest.mark.parametrize("cond,host,subnet", [
    (PhaseIs(1), False, False),
    (HasAlert(None, ()), False, False),
    (HasAlert("host", ()), True, False),
    (HasMark("flagged", "host"), True, False),
    (CountCompare("subnet", ">=", 2), False, True),
    (SubnetBlocked("subnet"), False, True),
    (And(HasMark("flagged", "host"), CountCompare("subnet", ">=", 2)), True, True),
    (Not(Or(PhaseIs(0), SubnetBlocked("subnet"))), False, True),
])
def test_uses_host_and_uses_subnet_look_through_the_whole_tree(cond, host, subnet):
    assert condition_uses_host(cond) is host
    assert condition_uses_subnet(cond) is subnet


@pytest.mark.parametrize("depth", [0, 1, 2, 10, 200])
def test_the_helpers_terminate_on_trees_of_any_depth(depth):
    assert condition_uses_host(_deep(HasMark("removed", "host"), depth)) is True
    assert condition_uses_subnet(_deep(PhaseIs(2), depth)) is False


@pytest.mark.parametrize("bad", [None, "host", 5, ActionSpec("Sleep", None)])
def test_the_helpers_reject_something_that_is_not_a_condition(bad):
    with pytest.raises(ValueError):
        condition_uses_host(bad)
    with pytest.raises(ValueError):
        condition_uses_subnet(bad)
