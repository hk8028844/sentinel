"""An 'analysed' mark expires, so a host that was clean when analysed is checked again.

Real data: user_host_3 was clean when analysed at step 17 and held escalate.sh by step 51."""

import pytest

from sentinel.dsl.policy_engine import ANALYSIS_TTL, PolicyEngine
from sentinel.dsl.policy_parser import PolicyParser
from sentinel.model.action import Action, ActionType
from sentinel.model.observation import Observation
from sentinel.model.security_event import SecurityEvent
from sentinel.runner.action_catalog import ActionCatalog

A = "blue_agent_0"
SUBNET = "restricted_zone_a_subnet"
H0 = f"{SUBNET}_user_host_0"
LABELS = [f"Analyse {H0}", f"Restore {H0}", f"Remove {H0}", "Monitor", "Sleep"]
RULE = "rule analyse_new: when alert(host) and not analysed(host) do Analyse(host);"
ANALYSE = Action(ActionType.ANALYSE, H0)
SLEEP = Action(ActionType.SLEEP)


def engine(**kwargs):
    return PolicyEngine(PolicyParser().parse(RULE), ActionCatalog(LABELS), **kwargs)


def obs(step, finished=None, alert=True):
    events = (SecurityEvent(step=step, host=H0, local_ip="10.0.26.10", local_port=22),) if alert else ()
    return Observation(
        step=step, agent=A, phase=0, events=events,
        success="TRUE" if finished else "UNKNOWN", last_action=finished,
    )


def analysed_at_step_3(eng):
    assert eng.decide(obs(1)) == ANALYSE
    assert eng.decide(obs(3, finished=f"Analyse {H0}")) == SLEEP  # now marked analysed
    return eng


def test_default_lifetime_is_twenty_steps():
    assert ANALYSIS_TTL == 20


@pytest.mark.parametrize("step,expected", [(4, SLEEP), (22, SLEEP), (23, ANALYSE), (60, ANALYSE)])
def test_the_mark_lasts_exactly_the_lifetime(step, expected):
    eng = analysed_at_step_3(engine())          # marked at step 3, so 19 steps later is step 22
    assert eng.decide(obs(step)) == expected


def test_a_custom_lifetime_is_respected():
    eng = analysed_at_step_3(engine(analysis_ttl=5))
    assert eng.decide(obs(7)) == SLEEP and eng.decide(obs(8)) == ANALYSE


def test_the_host_can_be_marked_again_after_it_expired():
    eng = analysed_at_step_3(engine(analysis_ttl=5))
    assert eng.decide(obs(8)) == ANALYSE
    assert eng.decide(obs(10, finished=f"Analyse {H0}")) == SLEEP
    assert eng.decide(obs(14)) == SLEEP and eng.decide(obs(15)) == ANALYSE


def test_restore_clears_the_mark_at_once():
    eng = analysed_at_step_3(engine())
    assert eng.decide(obs(5, finished=f"Restore {H0}")) == ANALYSE


def test_an_unfinished_analyse_does_not_set_the_mark():
    eng = engine()
    assert eng.decide(obs(1)) == ANALYSE
    assert eng.decide(Observation(step=2, agent=A, phase=0, success="FALSE", last_action=f"Analyse {H0}",
                                  events=obs(2).events)) == ANALYSE


@pytest.mark.parametrize("bad", [0, -1, 1.5, "20", None, True])
def test_rejects_a_bad_lifetime(bad):
    with pytest.raises(ValueError):
        engine(analysis_ttl=bad)


def test_the_rep_check_notices_marks_and_steps_disagreeing():
    eng = analysed_at_step_3(engine())
    eng._analysed_at["ghost_host"] = 1
    with pytest.raises(AssertionError):
        eng.decide(obs(4))
    eng = analysed_at_step_3(engine())
    eng._analysed_at.clear()
    with pytest.raises(AssertionError):
        eng.decide(obs(4))
