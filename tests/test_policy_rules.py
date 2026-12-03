"""FR-25: the policy file holds 10 rules and each rule fires on a stored observation.

How the tests work
------------------
The rules are tried top to bottom and the first one that fires wins. So rule 1
(`decoy_first`) would hide every other rule in a whole-file run. To test one rule
at a time, each test builds a policy that holds ONLY that rule (taken from the real
file) and feeds it small, hand-made observations shaped like the real CybORG ones.
Every rule has a "fires" test and a "does not fire" test. A separate group of tests
checks the whole file: it parses, validates, has the 10 expected rules, covers every
action except Monitor, and keeps its order.
"""

from pathlib import Path

import pytest

from sentinel.dsl.policy_engine import PolicyEngine
from sentinel.dsl.policy_parser import PolicyParser
from sentinel.dsl.syntax_tree import ACTION_NAMES, Policy
from sentinel.model.action import Action, ActionType
from sentinel.model.finding import FileFinding
from sentinel.model.observation import Observation
from sentinel.model.security_event import SecurityEvent
from sentinel.runner.action_catalog import ActionCatalog

POLICY_FILE = Path(__file__).resolve().parent.parent / "policies" / "defender_rules.sentinel"

A = "blue_agent_0"
SUBNET = "restricted_zone_a_subnet"
ADMIN = "admin_network_subnet"
INTERNET = "internet_subnet"
H0 = f"{SUBNET}_server_host_0"
H1 = f"{SUBNET}_server_host_1"

LABELS = [
    f"DeployDecoy {H0}",
    f"DeployDecoy {H1}",
    f"Analyse {H0}",
    f"Analyse {H1}",
    f"Remove {H0}",
    f"Remove {H1}",
    f"Restore {H0}",
    f"Restore {H1}",
    f"BlockTrafficZone {SUBNET} (10.0.26.0/24) <- {ADMIN} (10.0.90.0/24)",
    f"BlockTrafficZone {SUBNET} (10.0.26.0/24) <- {INTERNET} (10.0.30.0/24)",
    f"AllowTrafficZone {SUBNET} (10.0.26.0/24) <- {ADMIN} (10.0.90.0/24)",
    f"AllowTrafficZone {SUBNET} (10.0.26.0/24) <- {INTERNET} (10.0.30.0/24)",
    "Monitor",
    "Sleep",
]

SLEEP = Action(ActionType.SLEEP)
EXPECTED_RULES = (
    "decoy_first", "analyse_new", "analyse_probe", "remove_flood", "remove_flagged",
    "restore_pid", "restore_again", "block_spread", "allow_clear", "rest",
)


# ---- helpers ------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def file_policy() -> Policy:
    return PolicyParser().parse_file(POLICY_FILE)


@pytest.fixture
def catalog() -> ActionCatalog:
    return ActionCatalog(LABELS)


def engine_with_only(policy: Policy, rule_name: str, catalog: ActionCatalog) -> PolicyEngine:
    """An engine whose policy is the one named rule from the real file."""
    rules = tuple(r for r in policy.rules if r.name == rule_name)
    assert len(rules) == 1, f"rule {rule_name!r} not found exactly once"
    return PolicyEngine(Policy(rules, name=rule_name), catalog)


def obs(step=1, phase=0, success="UNKNOWN", last_action=None, events=(), findings=()) -> Observation:
    return Observation(
        step=step, agent=A, phase=phase, success=success,
        last_action=last_action, events=events, findings=findings,
    )


def event(host=H0, lport=22, rport=50000, pid=None, step=1) -> SecurityEvent:
    return SecurityEvent(
        step=step, host=host, local_ip="10.0.26.10", local_port=lport,
        remote_ip="10.0.90.2", remote_port=rport, pid=pid,
    )


def finding(host=H0, step=1) -> FileFinding:
    return FileFinding(step=step, host=host, name="escalate.sh", path="/tmp/", density=0.9)


def finished(action: Action, step: int) -> Observation:
    """The observation a defender gets when `action` has just finished successfully."""
    return obs(step=step, success="TRUE", last_action=action.label())


def flagged_obs(*hosts, step=1) -> Observation:
    return obs(step=step, findings=tuple(finding(h, step) for h in hosts))


# ---- the whole file -----------------------------------------------------------------------------

def test_the_file_parses_without_problems():
    result = PolicyParser().parse_file_with_errors(POLICY_FILE)
    assert result.ok, [str(i) for i in result.issues]


def test_the_file_has_the_ten_rules_in_order(file_policy):
    assert tuple(r.name for r in file_policy.rules) == EXPECTED_RULES
    assert len(file_policy.rules) >= 10


def test_the_file_covers_every_action_except_monitor(file_policy):
    used = {r.action.action for r in file_policy.rules}
    assert used == set(ACTION_NAMES)
    assert "Monitor" not in used


def test_the_file_passes_the_validator_for_a_real_catalog(file_policy, catalog):
    PolicyEngine(file_policy, catalog)  # raises ValueError if the validator rejects a rule


def test_first_matching_rule_in_file_order_wins(file_policy, catalog):
    # An alert on H1 matches rule 2 (analyse_new) AND rule 1 is true as well (no decoys),
    # so rule 1 wins because it comes first.
    engine = PolicyEngine(file_policy, catalog)
    assert engine.decide(obs(events=(event(H1),))) == Action(ActionType.DEPLOY_DECOY, H0)


# ---- rule 1: decoy_first ------------------------------------------------------------------------

def test_rule_1_decoy_first_fires_on_an_undecoyed_host(file_policy, catalog):
    engine = engine_with_only(file_policy, "decoy_first", catalog)
    assert engine.decide(obs()) == Action(ActionType.DEPLOY_DECOY, H0)


def test_rule_1_decoy_first_moves_on_once_a_host_has_a_decoy(file_policy, catalog):
    engine = engine_with_only(file_policy, "decoy_first", catalog)
    engine.decide(finished(Action(ActionType.DEPLOY_DECOY, H0), 3))
    assert engine.decide(obs(step=4)) == Action(ActionType.DEPLOY_DECOY, H1)


def test_rule_1_decoy_first_stops_when_every_host_has_one(file_policy, catalog):
    engine = engine_with_only(file_policy, "decoy_first", catalog)
    engine.decide(finished(Action(ActionType.DEPLOY_DECOY, H0), 3))
    engine.decide(finished(Action(ActionType.DEPLOY_DECOY, H1), 5))
    assert engine.decide(obs(step=6)) == SLEEP


# ---- rule 2: analyse_new ------------------------------------------------------------------------

def test_rule_2_analyse_new_fires_for_an_alerting_host(file_policy, catalog):
    engine = engine_with_only(file_policy, "analyse_new", catalog)
    assert engine.decide(obs(events=(event(H1),))) == Action(ActionType.ANALYSE, H1)


def test_rule_2_analyse_new_ignores_a_host_that_was_already_analysed(file_policy, catalog):
    engine = engine_with_only(file_policy, "analyse_new", catalog)
    engine.decide(finished(Action(ActionType.ANALYSE, H1), 5))
    assert engine.decide(obs(step=6, events=(event(H1, step=6),))) == SLEEP


def test_rule_2_analyse_new_does_nothing_without_an_alert(file_policy, catalog):
    engine = engine_with_only(file_policy, "analyse_new", catalog)
    assert engine.decide(obs()) == SLEEP


# ---- rule 3: analyse_probe ----------------------------------------------------------------------

def test_rule_3_analyse_probe_fires_on_three_different_ports(file_policy, catalog):
    engine = engine_with_only(file_policy, "analyse_probe", catalog)
    probe = tuple(event(H0, lport=p, rport=54000 + p) for p in (22, 25, 3390))
    assert engine.decide(obs(events=probe)) == Action(ActionType.ANALYSE, H0)


def test_rule_3_analyse_probe_needs_three_ports_not_two(file_policy, catalog):
    engine = engine_with_only(file_policy, "analyse_probe", catalog)
    two = tuple(event(H0, lport=p, rport=54000 + p) for p in (22, 25))
    assert engine.decide(obs(events=two)) == SLEEP


def test_rule_3_analyse_probe_counts_distinct_ports_only(file_policy, catalog):
    engine = engine_with_only(file_policy, "analyse_probe", catalog)
    same_port_three_times = tuple(event(H0, lport=22, rport=54000 + i) for i in range(3))
    assert engine.decide(obs(events=same_port_three_times)) == SLEEP


# ---- rule 4: remove_flood -----------------------------------------------------------------------

def test_rule_4_remove_flood_fires_on_six_connections_to_port_22(file_policy, catalog):
    engine = engine_with_only(file_policy, "remove_flood", catalog)
    flood = tuple(event(H0, lport=22, rport=56000 + i) for i in range(6))
    assert engine.decide(obs(events=flood)) == Action(ActionType.REMOVE, H0)


def test_rule_4_remove_flood_needs_more_than_five_connections(file_policy, catalog):
    engine = engine_with_only(file_policy, "remove_flood", catalog)
    five = tuple(event(H0, lport=22, rport=56000 + i) for i in range(5))
    assert engine.decide(obs(events=five)) == SLEEP


def test_rule_4_remove_flood_needs_port_22(file_policy, catalog):
    engine = engine_with_only(file_policy, "remove_flood", catalog)
    web = tuple(event(H0, lport=80, rport=56000 + i) for i in range(6))
    assert engine.decide(obs(events=web)) == SLEEP


# ---- rule 5: remove_flagged ---------------------------------------------------------------------

def test_rule_5_remove_flagged_fires_after_analyse_found_a_file(file_policy, catalog):
    engine = engine_with_only(file_policy, "remove_flagged", catalog)
    assert engine.decide(flagged_obs(H0)) == Action(ActionType.REMOVE, H0)


def test_rule_5_remove_flagged_does_not_fire_on_a_clean_host(file_policy, catalog):
    engine = engine_with_only(file_policy, "remove_flagged", catalog)
    assert engine.decide(obs(events=(event(H0),))) == SLEEP


def test_rule_5_remove_flagged_stops_once_the_host_was_removed(file_policy, catalog):
    engine = engine_with_only(file_policy, "remove_flagged", catalog)
    engine.decide(flagged_obs(H0, step=2))
    assert engine.decide(finished(Action(ActionType.REMOVE, H0), 5)) == SLEEP


# ---- rule 6: restore_pid ------------------------------------------------------------------------

def test_rule_6_restore_pid_fires_for_a_flagged_host_with_a_pid_alert(file_policy, catalog):
    engine = engine_with_only(file_policy, "restore_pid", catalog)
    both = obs(events=(event(H0, pid=9583),), findings=(finding(H0),))
    assert engine.decide(both) == Action(ActionType.RESTORE, H0)


def test_rule_6_restore_pid_needs_the_host_to_be_flagged(file_policy, catalog):
    engine = engine_with_only(file_policy, "restore_pid", catalog)
    assert engine.decide(obs(events=(event(H0, pid=9583),))) == SLEEP


def test_rule_6_restore_pid_needs_a_pid_in_the_alert(file_policy, catalog):
    engine = engine_with_only(file_policy, "restore_pid", catalog)
    no_pid = obs(events=(event(H0),), findings=(finding(H0),))
    assert engine.decide(no_pid) == SLEEP


# ---- rule 7: restore_again ----------------------------------------------------------------------

def test_rule_7_restore_again_fires_when_flagged_and_already_removed(file_policy, catalog):
    engine = engine_with_only(file_policy, "restore_again", catalog)
    engine.decide(flagged_obs(H0, step=2))
    assert engine.decide(finished(Action(ActionType.REMOVE, H0), 5)) == Action(ActionType.RESTORE, H0)


def test_rule_7_restore_again_needs_a_removal_first(file_policy, catalog):
    engine = engine_with_only(file_policy, "restore_again", catalog)
    assert engine.decide(flagged_obs(H0)) == SLEEP


def test_rule_7_restore_again_stops_after_a_restore_clears_the_marks(file_policy, catalog):
    engine = engine_with_only(file_policy, "restore_again", catalog)
    engine.decide(flagged_obs(H0, step=2))
    engine.decide(finished(Action(ActionType.REMOVE, H0), 5))
    assert engine.decide(finished(Action(ActionType.RESTORE, H0), 10)) == SLEEP


# ---- rule 8: block_spread -----------------------------------------------------------------------

def test_rule_8_block_spread_fires_when_two_hosts_in_a_subnet_are_flagged(file_policy, catalog):
    engine = engine_with_only(file_policy, "block_spread", catalog)
    assert engine.decide(flagged_obs(H0, H1)) == Action(ActionType.BLOCK_TRAFFIC, SUBNET, ADMIN)


def test_rule_8_block_spread_needs_two_flagged_hosts_not_one(file_policy, catalog):
    engine = engine_with_only(file_policy, "block_spread", catalog)
    assert engine.decide(flagged_obs(H0)) == SLEEP


def test_rule_8_block_spread_does_not_fire_in_mission_phase_1(file_policy, catalog):
    engine = engine_with_only(file_policy, "block_spread", catalog)
    during_phase_1 = obs(phase=1, findings=(finding(H0), finding(H1)))
    assert engine.decide(during_phase_1) == SLEEP


def test_rule_8_block_spread_fires_again_in_mission_phase_2(file_policy, catalog):
    engine = engine_with_only(file_policy, "block_spread", catalog)
    in_phase_2 = obs(phase=2, findings=(finding(H0), finding(H1)))
    assert engine.decide(in_phase_2) == Action(ActionType.BLOCK_TRAFFIC, SUBNET, ADMIN)


# ---- rule 9: allow_clear ------------------------------------------------------------------------

BLOCKED_FROM_ADMIN = Action(ActionType.BLOCK_TRAFFIC, SUBNET, ADMIN)


def test_rule_9_allow_clear_reopens_a_blocked_subnet_with_no_flagged_hosts(file_policy, catalog):
    engine = engine_with_only(file_policy, "allow_clear", catalog)
    engine.decide(finished(BLOCKED_FROM_ADMIN, 4))  # the block finished, so the subnet is blocked
    assert engine.decide(obs(step=5)) == Action(ActionType.ALLOW_TRAFFIC, SUBNET, ADMIN)


def test_rule_9_allow_clear_does_nothing_when_nothing_is_blocked(file_policy, catalog):
    engine = engine_with_only(file_policy, "allow_clear", catalog)
    assert engine.decide(obs()) == SLEEP


def test_rule_9_allow_clear_waits_while_hosts_are_still_flagged(file_policy, catalog):
    engine = engine_with_only(file_policy, "allow_clear", catalog)
    engine.decide(finished(BLOCKED_FROM_ADMIN, 4))
    assert engine.decide(flagged_obs(H0, step=5)) == SLEEP


# ---- rule 10: rest ------------------------------------------------------------------------------

def test_rule_10_rest_asks_for_sleep_when_nothing_alerts(file_policy, catalog):
    engine = engine_with_only(file_policy, "rest", catalog)
    assert engine.decide(obs()) == SLEEP


def test_rule_10_rest_fires_only_when_the_observation_is_quiet(file_policy, catalog):
    # Sleep is also the fallback, so decide() cannot show whether rule 10 itself fired.
    # We ask the engine's rule matcher directly (it returns None when the rule does not fire).
    engine = engine_with_only(file_policy, "rest", catalog)
    rule = file_policy.rules[-1]
    assert rule.name == "rest"
    assert engine._try_rule(rule, obs()) == SLEEP
    assert engine._try_rule(rule, obs(events=(event(H0),))) is None