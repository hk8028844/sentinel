import pytest

from sentinel.dsl.policy_engine import PolicyEngine
from sentinel.dsl.policy_parser import PolicyParser
from sentinel.dsl.policy_validator import DSL_TO_TYPE, PERMITTED_TYPES, PolicyValidator
from sentinel.dsl.syntax_tree import (
    ActionSpec,
    PhaseIs,
    Policy,
    Rule,
)
from sentinel.model.action import Action, ActionType
from sentinel.model.observation import Observation
from sentinel.model.security_event import SecurityEvent
from sentinel.runner.action_catalog import ActionCatalog

SUBNET = "restricted_zone_a_subnet"
OTHER_SUBNET = "operational_zone_a_subnet"
ADMIN = "admin_network_subnet"
H0 = f"{SUBNET}_server_host_0"
OUTSIDE_HOST = f"{OTHER_SUBNET}_server_host_0"

FULL_LABELS = [
    f"DeployDecoy {H0}",
    f"Analyse {H0}",
    f"Remove {H0}",
    f"Restore {H0}",
    f"BlockTrafficZone {SUBNET} (10.0.26.0/24) <- {ADMIN} (10.0.90.0/24)",
    f"AllowTrafficZone {SUBNET} (10.0.26.0/24) <- {ADMIN} (10.0.90.0/24)",
    "Monitor",
    "Sleep",
]

HOST_ONLY_LABELS = [
    f"DeployDecoy {H0}",
    f"Analyse {H0}",
    f"Remove {H0}",
    f"Restore {H0}",
    "Monitor",
    "Sleep",
]

TEN_RULES = """
rule decoy_first: when not decoyed(host) do DeployDecoy(host);
rule analyse_new: when alert(host) and not analysed(host) do Analyse(host);
rule analyse_probe: when alert(host, ports >= 3) do Analyse(host);
rule remove_flood: when alert(host, connections > 5, port == 22) do Remove(host);
rule remove_flagged: when flagged(host) and not removed(host) do Remove(host);
rule restore_pid: when alert(host, has_pid) and flagged(host) do Restore(host);
rule restore_again: when flagged(host) and removed(host) do Restore(host);
rule block_spread: when flagged_count(subnet) >= 2 and not phase(0) do BlockTraffic(subnet);
rule allow_clear: when blocked(subnet) and flagged_count(subnet) == 0 do AllowTraffic(subnet);
rule rest: when not alert() do Sleep;
"""


@pytest.fixture
def validator():
    return PolicyValidator()


@pytest.fixture
def full_catalog():
    return ActionCatalog(FULL_LABELS)


def parse(text):
    return PolicyParser().parse(text, name="test")


# ---- Valid policies ---------------------------------------------------------------------------

def test_validator_passes_check_rep(validator):
    assert validator._check_rep() is True


def test_accepts_all_ten_rules_against_full_catalog(validator, full_catalog):
    policy = parse(TEN_RULES)
    assert validator.errors(policy, full_catalog) == ()
    validator.validate(policy, full_catalog)


def test_sleep_only_policy_passes_even_on_minimal_catalog(validator):
    minimal = ActionCatalog(["Monitor", "Sleep"])
    policy = parse("rule rest: when not alert() do Sleep;")
    assert validator.errors(policy, minimal) == ()
    validator.validate(policy, minimal)


# ---- Actions missing or [Invalid] in the defender's catalog -----------------------------------

@pytest.mark.parametrize("dsl_rule", [
    "rule b: when phase(1) do BlockTraffic(subnet);",
    "rule a: when phase(1) do AllowTraffic(subnet);",
])
def test_rejects_traffic_action_when_defender_lacks_subnet_traffic_control(validator, dsl_rule):
    host_only = ActionCatalog(HOST_ONLY_LABELS)
    policy = parse(dsl_rule)
    assert len(validator.errors(policy, host_only)) == 1
    with pytest.raises(ValueError):
        validator.validate(policy, host_only)


def test_rejects_traffic_action_when_only_invalid_label_exists(validator):
    cat = ActionCatalog([
        f"Analyse {H0}",
        f"[Invalid] BlockTrafficZone {SUBNET} (10.0.26.0/24) <- {ADMIN} (10.0.90.0/24)",
        "Monitor",
        "Sleep",
    ])
    policy = parse("rule b: when phase(1) do BlockTraffic(subnet);")
    with pytest.raises(ValueError, match="BlockTraffic"):
        validator.validate(policy, cat)


@pytest.mark.parametrize("action_name,cond", [
    ("DeployDecoy", "not decoyed(host)"),
    ("Analyse", "alert(host)"),
    ("Remove", "flagged(host)"),
    ("Restore", "flagged(host)"),
])
def test_rejects_host_action_unavailable_in_catalog(validator, action_name, cond):
    # Catalog has only Sleep + Monitor (or every host action is [Invalid])
    cat = ActionCatalog([
        f"[Invalid] {action_name} {H0}",
        "Monitor",
        "Sleep",
    ])
    policy = parse(f"rule r: when {cond} do {action_name}(host);")
    errs = validator.errors(policy, cat)
    assert len(errs) >= 1
    with pytest.raises(ValueError, match=action_name):
        validator.validate(policy, cat)


# ---- Conditions referencing targets the defender does not own ---------------------------------

@pytest.mark.parametrize("cond", [
    "flagged_count(subnet) >= 1",
    "blocked(subnet)",
])
def test_rejects_subnet_condition_when_catalog_has_no_subnets(validator, cond):
    host_only = ActionCatalog(HOST_ONLY_LABELS)
    policy = parse(f"rule r: when {cond} do Sleep;")
    with pytest.raises(ValueError, match="subnet"):
        validator.validate(policy, host_only)


@pytest.mark.parametrize("cond", [
    "alert(host)",
    "flagged(host)",
])
def test_rejects_host_condition_when_catalog_has_no_hosts(validator, cond):
    minimal = ActionCatalog(["Monitor", "Sleep"])
    policy = parse(f"rule r: when {cond} do Sleep;")
    with pytest.raises(ValueError, match="host"):
        validator.validate(policy, minimal)


@pytest.mark.parametrize("matching_host_action", [[], [f"Remove {H0}"]])
def test_rejects_host_subnet_rule_without_an_analysable_bound_host(validator, matching_host_action):
    policy = parse("rule r: when alert(host) and flagged_count(subnet) == 0 do Analyse(host);")
    catalog = ActionCatalog([
        f"Analyse {OUTSIDE_HOST}",
        *matching_host_action,
        FULL_LABELS[4],
        f"BlockTrafficZone owned_b (10.0.25.0/24) <- {ADMIN} (10.0.90.0/24)",
        "Sleep",
    ])
    with pytest.raises(ValueError, match="rule 'r'.*no usable target"):
        validator.validate(policy, catalog)
    with pytest.raises(ValueError, match="no usable target"):
        PolicyEngine(policy, catalog)


def test_host_subnet_rule_runs_with_a_matching_analysis_target(validator, full_catalog):
    policy = parse("rule r: when alert(host) and flagged_count(subnet) == 0 do Analyse(host);")
    validator.validate(policy, full_catalog)
    obs = Observation(step=1, agent="blue_agent_0", phase=0, events=(
        SecurityEvent(step=1, host=H0, local_ip="10.0.26.1", local_port=22),
    ))
    assert PolicyEngine(policy, full_catalog).decide(obs) == Action(ActionType.ANALYSE, H0)


@pytest.mark.parametrize("traffic_labels", [
    [FULL_LABELS[5]],
    [FULL_LABELS[4], FULL_LABELS[5].replace(SUBNET, OTHER_SUBNET)],
    [FULL_LABELS[4], FULL_LABELS[5].replace(ADMIN, "other_source")],
])
def test_allow_requires_matching_block_destination_and_source(validator, traffic_labels):
    policy = parse("rule a: when blocked(subnet) do AllowTraffic(subnet);")
    with pytest.raises(ValueError, match="AllowTraffic.*no usable target"):
        validator.validate(policy, ActionCatalog(["Sleep", *traffic_labels]))


def test_allow_runs_after_the_matching_route_is_blocked(validator, full_catalog):
    policy = parse("rule a: when blocked(subnet) do AllowTraffic(subnet);")
    validator.validate(policy, full_catalog)
    engine = PolicyEngine(policy, full_catalog)
    obs = Observation(step=1, agent="blue_agent_0", phase=0, success="TRUE",
                      last_action=Action(ActionType.BLOCK_TRAFFIC, SUBNET, ADMIN).label())
    assert engine.decide(obs) == Action(ActionType.ALLOW_TRAFFIC, SUBNET, ADMIN)


# ---- Hand-built AST checks & multi-error reporting --------------------------------------------

def test_rejects_duplicate_rule_names_in_hand_built_policy(validator, full_catalog):
    r1 = Rule("dup", PhaseIs(0), ActionSpec("Sleep", None))
    r2 = Rule("dup", PhaseIs(1), ActionSpec("Sleep", None))
    with pytest.raises(ValueError, match="dup"):
        validator.validate(Policy((r1, r2)), full_catalog)


def test_rejects_unbound_host_action_in_hand_built_policy(validator, full_catalog):
    r = Rule("bad", PhaseIs(1), ActionSpec("Remove", "host"))
    with pytest.raises(ValueError, match="host"):
        validator.validate(Policy((r,)), full_catalog)


def test_collects_all_validation_errors_in_one_pass(validator):
    minimal = ActionCatalog(["Monitor", "Sleep"])
    policy = parse(
        """
        rule r1: when alert(host) do Analyse(host);
        rule r2: when flagged_count(subnet) >= 1 do BlockTraffic(subnet);
        rule r3: when not alert() do Sleep;
        """
    )
    errs = validator.errors(policy, minimal)
    assert len(errs) >= 2
    assert any("r1" in e for e in errs)
    assert any("r2" in e for e in errs)
    assert not any("r3" in e for e in errs)


# ---- Concrete Action target validation (outside defender's subnet) ----------------------------

def test_validate_action_accepts_usable_action_in_subnet(validator, full_catalog):
    validator.validate_action(Action(ActionType.REMOVE, H0), full_catalog)
    validator.validate_action(Action(ActionType.BLOCK_TRAFFIC, SUBNET, ADMIN), full_catalog)


@pytest.mark.parametrize("bad_action", [
    Action(ActionType.REMOVE, OUTSIDE_HOST),
    Action(ActionType.BLOCK_TRAFFIC, OTHER_SUBNET, ADMIN),
    Action(ActionType.ANALYSE, "unknown_host"),
])
def test_validate_action_rejects_target_outside_defenders_catalog(validator, full_catalog, bad_action):
    with pytest.raises(ValueError):
        validator.validate_action(bad_action, full_catalog)


# ---- Bad inputs & PolicyEngine integration ----------------------------------------------------

def test_rejects_non_policy_or_non_catalog(validator, full_catalog):
    policy = parse("rule rest: when not alert() do Sleep;")
    with pytest.raises(ValueError):
        validator.validate("not a policy", full_catalog)
    with pytest.raises(ValueError):
        validator.validate(policy, "not a catalog")
    with pytest.raises(ValueError):
        validator.validate_action("Sleep", full_catalog)
    with pytest.raises(ValueError):
        validator.validate_action(Action(ActionType.SLEEP), "not a catalog")


def test_policy_engine_accepts_optional_validator(validator, full_catalog):
    good = parse(TEN_RULES)
    eng = PolicyEngine(good, full_catalog, validator=validator)
    assert eng._check_rep() is True

    bad = parse("rule b: when phase(1) do BlockTraffic(subnet);")
    with pytest.raises(ValueError):
        PolicyEngine(bad, ActionCatalog(HOST_ONLY_LABELS), validator=validator)

    with pytest.raises(ValueError):
        PolicyEngine(good, full_catalog, validator="not a validator")
# ---- Monitor is automatic, so it is not a permitted policy action ------------------------------

def test_monitor_is_not_a_permitted_action(validator, full_catalog):
    assert ActionType.MONITOR not in PERMITTED_TYPES
    with pytest.raises(ValueError):
        validator.validate_action(Action(ActionType.MONITOR), full_catalog)


def test_every_action_the_dsl_can_express_is_permitted(validator, full_catalog):
    assert set(PERMITTED_TYPES) == set(DSL_TO_TYPE.values())
    for action in (Action(ActionType.SLEEP), Action(ActionType.REMOVE, H0),
                   Action(ActionType.BLOCK_TRAFFIC, SUBNET, ADMIN)):
        validator.validate_action(action, full_catalog)


# ---- the engine validates by default -----------------------------------------------------------

def test_engine_rejects_a_policy_the_catalog_cannot_run_even_without_a_validator():
    bad = parse("rule b: when phase(1) do BlockTraffic(subnet);")
    with pytest.raises(ValueError, match="no usable target"):
        PolicyEngine(bad, ActionCatalog(HOST_ONLY_LABELS))


def test_engine_accepts_a_valid_policy_without_passing_a_validator(full_catalog):
    assert PolicyEngine(parse(TEN_RULES), full_catalog)._check_rep() is True


def test_engine_uses_the_validator_it_is_given(full_catalog):
    class Strict(PolicyValidator):
        def validate(self, policy, catalog):
            raise ValueError("strict validator says no")

    with pytest.raises(ValueError, match="strict validator says no"):
        PolicyEngine(parse(TEN_RULES), full_catalog, validator=Strict())
