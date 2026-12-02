import pytest

from sentinel.dsl.policy_engine import PolicyEngine
from sentinel.dsl.policy_parser import PolicyParser
from sentinel.dsl.syntax_tree import (
    ActionSpec,
    And,
    HasAlert,
    HasMark,
    Not,
    Or,
    PhaseIs,
    Policy,
    Rule,
)
from sentinel.model.action import Action, ActionType
from sentinel.model.finding import FileFinding
from sentinel.model.observation import Observation
from sentinel.model.security_event import SecurityEvent
from sentinel.runner.action_catalog import ActionCatalog
from sentinel.runner.defender import Defender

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


@pytest.fixture
def catalog():
    return ActionCatalog(LABELS)


def obs(
    step=1,
    phase=0,
    success="UNKNOWN",
    last_action=None,
    events=(),
    findings=(),
    agent=A,
):
    return Observation(
        step=step,
        agent=agent,
        phase=phase,
        success=success,
        last_action=last_action,
        events=events,
        findings=findings,
    )


def event(host=H0, step=1, lport=22, rport=50000, pid=None):
    return SecurityEvent(
        step=step,
        host=host,
        local_ip="10.0.26.10",
        local_port=lport,
        remote_ip="10.0.90.2",
        remote_port=rport,
        pid=pid,
    )


def finding(host=H0, step=2, name="escalate.sh"):
    return FileFinding(step=step, host=host, name=name, path="/tmp/", density=0.9)


def engine(dsl_text, cat):
    policy = PolicyParser().parse(dsl_text, name="test")
    return PolicyEngine(policy, cat)


# ---- Construction & rep invariant -------------------------------------------------------------

def test_engine_passes_check_rep_and_rejects_bad_inputs(catalog):
    p = Policy((Rule("rest", Not(HasAlert(None, ())), ActionSpec("Sleep", None)),))
    eng = PolicyEngine(p, catalog)
    assert eng._check_rep() is True
    with pytest.raises(ValueError):
        PolicyEngine("not a policy", catalog)
    with pytest.raises(ValueError):
        PolicyEngine(p, "not a catalog")


def test_engine_plugs_into_defender(catalog):
    eng = engine("rule rest: when not alert() do Sleep;", catalog)
    move = Defender(A, catalog, eng).choose(obs())
    assert move.action == Action(ActionType.SLEEP)
    assert not move.replaced and not move.skipped


# ---- First matching rule wins & Sleep fallback ------------------------------------------------

def test_first_matching_rule_in_file_order_wins(catalog):
    eng = engine(
        """
        rule first: when alert(host) do Analyse(host);
        rule second: when alert(host) do Remove(host);
        """,
        catalog,
    )
    assert eng.decide(obs(events=(event(H1),))) == Action(ActionType.ANALYSE, H1)


def test_defaults_to_sleep_when_no_rule_matches(catalog):
    eng = engine("rule only_on_alert: when alert(host) do Analyse(host);", catalog)
    assert eng.decide(obs(events=())) == Action(ActionType.SLEEP)


# ---- Recursive boolean evaluation (And, Or, Not) ----------------------------------------------

def test_evaluates_nested_boolean_conditions_recursively(catalog):
    eng = engine(
        "rule nested: when (alert(host) or flagged(host)) and not phase(2) do Remove(host);",
        catalog,
    )
    assert eng.decide(obs(phase=0, events=(event(H0),))) == Action(ActionType.REMOVE, H0)
    assert eng.decide(obs(phase=2, events=(event(H0),))) == Action(ActionType.SLEEP)


def test_not_alert_any_matches_only_when_observation_has_no_events(catalog):
    eng = engine("rule rest: when not alert() do Sleep;", catalog)
    assert eng.decide(obs(events=())) == Action(ActionType.SLEEP)
    # Does not match when an event exists, falls back to Sleep anyway unless another rule exists
    eng2 = engine(
        """
        rule rest: when not alert() do Sleep;
        rule act: when alert(host) do Analyse(host);
        """,
        catalog,
    )
    assert eng2.decide(obs(events=())) == Action(ActionType.SLEEP)
    assert eng2.decide(obs(events=(event(H0),))) == Action(ActionType.ANALYSE, H0)


# ---- Alert field tests (ports, connections, port, has_pid) ------------------------------------

def test_analyse_probe_matches_distinct_local_ports(catalog):
    eng = engine("rule probe: when alert(host, ports >= 3) do Analyse(host);", catalog)
    two_ports = (event(H0, lport=22), event(H0, lport=22), event(H0, lport=80))
    three_ports = (event(H0, lport=22), event(H0, lport=80), event(H0, lport=443))
    assert eng.decide(obs(events=two_ports)) == Action(ActionType.SLEEP)
    assert eng.decide(obs(events=three_ports)) == Action(ActionType.ANALYSE, H0)


def test_remove_flood_matches_connection_count_and_port(catalog):
    eng = engine("rule flood: when alert(host, connections > 5, port == 22) do Remove(host);", catalog)
    five = tuple(event(H0, lport=22, rport=50000 + i) for i in range(5))
    five_plus_pid = five + (
        SecurityEvent(step=1, host=H0, local_ip="10.0.26.10", pid=9583),
    )
    six_wrong_port = tuple(event(H0, lport=80, rport=50000 + i) for i in range(6))
    six_identical_ssh = tuple(event(H0, lport=22, rport=56967) for _ in range(6))
    assert eng.decide(obs(events=five)) == Action(ActionType.SLEEP)
    assert eng.decide(obs(events=five_plus_pid)) == Action(ActionType.SLEEP)
    assert eng.decide(obs(events=six_wrong_port)) == Action(ActionType.SLEEP)
    assert eng.decide(obs(events=six_identical_ssh)) == Action(ActionType.REMOVE, H0)


def test_alert_has_pid_matches_only_events_with_pid(catalog):
    eng = engine("rule pid_rule: when alert(host, has_pid) do Analyse(host);", catalog)
    assert eng.decide(obs(events=(event(H0, pid=None),))) == Action(ActionType.SLEEP)
    assert eng.decide(obs(events=(event(H0, pid=9583),))) == Action(ActionType.ANALYSE, H0)


# ---- Host marks lifecycle (decoyed, analysed, flagged, removed, restored) ---------------------

def test_marks_update_from_completed_actions_and_findings(catalog):
    eng = engine(
        """
        rule decoy_first: when not decoyed(host) do DeployDecoy(host);
        rule analyse_new: when alert(host) and not analysed(host) do Analyse(host);
        rule remove_flagged: when flagged(host) and not removed(host) do Remove(host);
        rule restore_again: when flagged(host) and removed(host) do Restore(host);
        """,
        catalog,
    )
    # Step 1: H0 gets decoyed first
    assert eng.decide(obs(step=1)) == Action(ActionType.DEPLOY_DECOY, H0)
    # Step 2: H0 decoy finished -> H1 gets decoyed
    assert eng.decide(obs(step=2, success="TRUE", last_action=f"DeployDecoy {H0}")) == Action(
        ActionType.DEPLOY_DECOY, H1
    )
    # Step 3: H1 decoy finished, alert on H0 -> Analyse H0
    assert eng.decide(
        obs(step=3, success="TRUE", last_action=f"DeployDecoy {H1}", events=(event(H0, step=3),))
    ) == Action(ActionType.ANALYSE, H0)
    # Step 4: Analyse H0 finished with a FileFinding -> H0 is analysed + flagged -> Remove H0
    assert eng.decide(
        obs(
            step=4,
            success="TRUE",
            last_action=f"Analyse {H0}",
            findings=(finding(H0, step=4),),
        )
    ) == Action(ActionType.REMOVE, H0)
    # Step 5: Remove H0 finished -> H0 is still flagged and now removed -> Restore H0
    assert eng.decide(obs(step=5, success="TRUE", last_action=f"Remove {H0}")) == Action(
        ActionType.RESTORE, H0
    )
    # Step 6: Restore H0 finished -> clears marks on H0 so decoy_first deploys a fresh decoy on H0
    assert eng.decide(obs(step=6, success="TRUE", last_action=f"Restore {H0}")) == Action(
        ActionType.DEPLOY_DECOY, H0
    )


def test_failed_action_does_not_set_mark(catalog):
    eng = engine("rule decoy_first: when not decoyed(host) do DeployDecoy(host);", catalog)
    assert eng.decide(obs(step=1)) == Action(ActionType.DEPLOY_DECOY, H0)
    assert eng.decide(obs(step=2, success="FALSE", last_action=f"DeployDecoy {H0}")) == Action(
        ActionType.DEPLOY_DECOY, H0
    )


# ---- Subnet count, blocked state and traffic actions ------------------------------------------

def test_block_spread_and_allow_clear_on_subnet(catalog):
    eng = engine(
        """
        rule block_spread: when flagged_count(subnet) >= 2 and not phase(0) do BlockTraffic(subnet);
        rule allow_clear: when blocked(subnet) and flagged_count(subnet) == 0 do AllowTraffic(subnet);
        rule rest: when not alert() do Sleep;
        """,
        catalog,
    )
    # Two hosts flagged via findings on step 1 -> immediately triggers BlockTraffic(SUBNET)
    act = eng.decide(obs(step=1, phase=1, findings=(finding(H0, step=1), finding(H1, step=1))))
    assert act.type == ActionType.BLOCK_TRAFFIC and act.target == SUBNET and act.source in (ADMIN, INTERNET)

    # Confirm the block succeeded -> blocked(subnet) is now True
    # Restore both hosts so flagged_count(subnet) becomes 0
    eng.decide(obs(step=2, phase=1, success="TRUE", last_action=act.label()))
    eng.decide(obs(step=3, phase=1, success="TRUE", last_action=f"Restore {H0}"))
    clear_act = eng.decide(obs(step=4, phase=1, success="TRUE", last_action=f"Restore {H1}"))
    assert clear_act == Action(ActionType.ALLOW_TRAFFIC, SUBNET, act.source)

    # After AllowTraffic succeeds, blocked(subnet) is False -> falls back to Sleep
    assert eng.decide(obs(step=5, phase=1, success="TRUE", last_action=clear_act.label())) == Action(
        ActionType.SLEEP
    )


def test_rejects_non_observation():
    eng = engine("rule rest: when not alert() do Sleep;", ActionCatalog(LABELS))
    with pytest.raises(ValueError):
        eng.decide("not an observation")


#  Rep exposure & isolation between engine instances ----------------------------------------

def test_two_engines_do_not_share_marks(catalog):
    text = "rule decoy_first: when not decoyed(host) do DeployDecoy(host);"
    e1 = engine(text, catalog)
    e2 = engine(text, catalog)
    e1.decide(obs(step=1, success="TRUE", last_action=f"DeployDecoy {H0}"))
    assert e1.decide(obs(step=2)) == Action(ActionType.DEPLOY_DECOY, H1)
    assert e2.decide(obs(step=2)) == Action(ActionType.DEPLOY_DECOY, H0)


def test_skips_host_with_unusable_action_and_picks_next_usable_host():
    partial_catalog = ActionCatalog([
        f"Analyse {H0}",
        f"[Invalid] Remove {H0}",
        f"Remove {H1}",
        "Monitor",
        "Sleep",
    ])
    eng = engine("rule remove_flagged: when flagged(host) do Remove(host);", partial_catalog)
    act = eng.decide(obs(step=1, findings=(finding(H0, step=1), finding(H1, step=1))))
    assert act == Action(ActionType.REMOVE, H1)

