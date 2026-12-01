"""A defender that owns several subnets (agent 4 owns three HQ subnets) must treat
`subnet` as a variable, like `host`, instead of always using its first subnet."""

import pytest

from sentinel.dsl.policy_engine import PolicyEngine
from sentinel.dsl.policy_parser import PolicyParser
from sentinel.model.action import Action, ActionType
from sentinel.model.finding import FileFinding
from sentinel.model.observation import Observation
from sentinel.runner.action_catalog import ActionCatalog

A = "blue_agent_4"
PUBLIC, ADMIN, OFFICE = "public_access_zone_subnet", "admin_network_subnet", "office_network_subnet"
OUTSIDE, CONTRACTOR = "internet_subnet", "contractor_network_subnet"
HOSTS = {
    PUBLIC: [f"{PUBLIC}_user_host_0", f"{PUBLIC}_user_host_1"],
    ADMIN: [f"{ADMIN}_user_host_0", f"{ADMIN}_user_host_1"],
    OFFICE: [f"{OFFICE}_server_host_0"],
}


def labels():
    out = ["Monitor", "Sleep"]
    for subnet, hosts in HOSTS.items():
        for h in hosts:
            out += [f"Analyse {h}", f"Remove {h}", f"Restore {h}", f"DeployDecoy {h}"]
        for source in (OUTSIDE, CONTRACTOR):
            out += [f"BlockTrafficZone {subnet} (10.0.0.0/24) <- {source} (10.0.9.0/24)",
                    f"AllowTrafficZone {subnet} (10.0.0.0/24) <- {source} (10.0.9.0/24)"]
    return out


def engine(text):
    return PolicyEngine(PolicyParser().parse(text), ActionCatalog(labels()))


def obs(step=1, success="UNKNOWN", last_action=None, findings=()):
    return Observation(step=step, agent=A, phase=1, success=success, last_action=last_action, findings=findings)


def flag(*hosts, step=1):
    return tuple(FileFinding(step=step, host=h, name="x.sh", path="/tmp/", density=0.9) for h in hosts)


BLOCK = "rule block: when flagged_count(subnet) >= 2 do BlockTraffic(subnet);"


def test_block_targets_the_subnet_that_has_the_flagged_hosts_not_the_first_one():
    eng = engine(BLOCK)
    act = eng.decide(obs(findings=flag(*HOSTS[ADMIN])))
    assert act.type == ActionType.BLOCK_TRAFFIC and act.target == ADMIN


def test_flagged_hosts_in_different_subnets_are_counted_separately():
    eng = engine(BLOCK)
    one_each = flag(HOSTS[PUBLIC][0], HOSTS[ADMIN][0], HOSTS[OFFICE][0])
    assert eng.decide(obs(findings=one_each)) == Action(ActionType.SLEEP)


def test_the_first_subnet_in_catalog_order_wins_when_several_qualify():
    eng = engine(BLOCK)
    act = eng.decide(obs(findings=flag(*HOSTS[PUBLIC], *HOSTS[ADMIN])))
    assert act.target == PUBLIC


def test_blocking_is_tracked_per_subnet():
    eng = engine("rule allow: when blocked(subnet) do AllowTraffic(subnet);\n" + BLOCK)
    first = eng.decide(obs(step=1, findings=flag(*HOSTS[ADMIN])))
    assert (first.type, first.target) == (ActionType.BLOCK_TRAFFIC, ADMIN)
    # the Block finishes: only ADMIN counts as blocked, so Allow reopens ADMIN
    again = eng.decide(obs(step=2, success="TRUE", last_action=first.label()))
    assert again == Action(ActionType.ALLOW_TRAFFIC, ADMIN, first.source)


def test_a_block_in_one_subnet_does_not_make_another_subnet_blocked():
    eng = engine("rule allow_clear: when blocked(subnet) and flagged_count(subnet) == 0 do AllowTraffic(subnet);")
    eng.decide(obs(step=1, findings=flag(*HOSTS[ADMIN])))
    block = Action(ActionType.BLOCK_TRAFFIC, ADMIN, OUTSIDE)
    # ADMIN is blocked but still has flagged hosts; PUBLIC and OFFICE are clean but not blocked
    assert eng.decide(obs(step=2, success="TRUE", last_action=block.label())) == Action(ActionType.SLEEP)


def test_host_and_subnet_together_use_that_hosts_subnet():
    eng = engine("rule r: when flagged(host) and flagged_count(subnet) >= 2 do Remove(host);")
    findings = flag(HOSTS[PUBLIC][0], *HOSTS[ADMIN])      # one flagged in PUBLIC, two in ADMIN
    assert eng.decide(obs(findings=findings)) == Action(ActionType.REMOVE, HOSTS[ADMIN][0])


def test_block_uses_the_first_unblocked_source_of_that_subnet():
    eng = engine(BLOCK)
    first = eng.decide(obs(step=1, findings=flag(*HOSTS[ADMIN])))
    assert first.source == OUTSIDE
    second = eng.decide(obs(step=2, success="TRUE", last_action=first.label()))
    assert second == Action(ActionType.BLOCK_TRAFFIC, ADMIN, CONTRACTOR)


def test_a_single_subnet_defender_still_works():
    labs = ["Monitor", "Sleep", f"Remove {PUBLIC}_user_host_0", f"Remove {PUBLIC}_user_host_1",
            f"BlockTrafficZone {PUBLIC} (10.0.0.0/24) <- {OUTSIDE} (10.0.9.0/24)"]
    eng = PolicyEngine(PolicyParser().parse(BLOCK), ActionCatalog(labs))
    hosts = (f"{PUBLIC}_user_host_0", f"{PUBLIC}_user_host_1")
    assert eng.decide(obs(findings=flag(*hosts))) == Action(ActionType.BLOCK_TRAFFIC, PUBLIC, OUTSIDE)
