import pytest
from dataclasses import FrozenInstanceError

from sentinel.model.action import Action, ActionType
from sentinel.model.observation import Observation
from sentinel.runner.action_catalog import ActionCatalog
from sentinel.runner.defender import Defender, Move, SleepPolicy

A = "blue_agent_0"
H0 = "restricted_zone_a_subnet_server_host_0"
H3 = "restricted_zone_a_subnet_server_host_3"

LABELS = [
    f"Analyse {H0}",                       # 0
    f"[Invalid] Analyse {H3}",             # 1
    f"Remove {H0}",                        # 2
    "Monitor",                             # 3
    "Sleep",                               # 4
]


class Scripted:
    """A policy that returns a fixed action and counts how often it was asked."""

    def __init__(self, action):
        self.action = action
        self.calls = 0

    def decide(self, observation):
        self.calls += 1
        return self.action


def obs(success="UNKNOWN", agent=A, step=3):
    return Observation(step=step, agent=agent, phase=0, success=success)


@pytest.fixture
def catalog():
    return ActionCatalog(LABELS)


# ---- Move -------------------------------------------------------------------------------------

def test_move_is_immutable():
    m = Move(index=4, action=Action(ActionType.SLEEP))
    with pytest.raises(FrozenInstanceError):
        m.index = 1


@pytest.mark.parametrize("index", [-1, 1.5, "4", True])
def test_move_rejects_a_bad_index(index):
    with pytest.raises(ValueError):
        Move(index=index, action=Action(ActionType.SLEEP))


def test_move_rejects_a_non_action():
    with pytest.raises(ValueError):
        Move(index=4, action="Sleep")


def test_move_cannot_be_both_replaced_and_skipped():
    with pytest.raises(ValueError):
        Move(index=4, action=Action(ActionType.SLEEP), replaced=True, skipped=True)


# ---- SleepPolicy ------------------------------------------------------------------------------

def test_sleep_policy_always_sleeps():
    assert SleepPolicy().decide(obs()) == Action(ActionType.SLEEP)


# ---- Defender ---------------------------------------------------------------------------------

def test_sends_the_index_of_the_chosen_action(catalog):
    d = Defender(A, catalog, Scripted(Action(ActionType.REMOVE, H0)))
    assert d.choose(obs()) == Move(2, Action(ActionType.REMOVE, H0))


def test_replaces_an_unusable_action_with_sleep_and_says_so(catalog):
    asked = Action(ActionType.ANALYSE, H3)
    m = Defender(A, catalog, Scripted(asked)).choose(obs())
    assert m.index == 4 and m.replaced and not m.skipped
    assert m.action == asked          # keeps what the policy asked for, so it can be logged


def test_a_busy_defender_sends_sleep_and_does_not_ask_the_policy(catalog):
    policy = Scripted(Action(ActionType.REMOVE, H0))
    m = Defender(A, catalog, policy).choose(obs("IN_PROGRESS"))
    assert m.index == 4 and m.skipped and not m.replaced
    assert m.action == Action(ActionType.SLEEP)
    assert policy.calls == 0


@pytest.mark.parametrize("success", ["TRUE", "FALSE", "UNKNOWN"])
def test_an_idle_defender_asks_the_policy_once(catalog, success):
    policy = Scripted(Action(ActionType.MONITOR))
    Defender(A, catalog, policy).choose(obs(success))
    assert policy.calls == 1


def test_rejects_an_observation_for_another_agent(catalog):
    with pytest.raises(ValueError):
        Defender(A, catalog, SleepPolicy()).choose(obs(agent="blue_agent_1"))


def test_rejects_a_policy_that_returns_something_else(catalog):
    with pytest.raises(ValueError):
        Defender(A, catalog, Scripted("Sleep")).choose(obs())


@pytest.mark.parametrize("agent", ["", None, 5])
def test_rejects_a_bad_agent_name(catalog, agent):
    with pytest.raises(ValueError):
        Defender(agent, catalog, SleepPolicy())


def test_exposes_its_agent_name(catalog):
    assert Defender(A, catalog, SleepPolicy()).agent == A