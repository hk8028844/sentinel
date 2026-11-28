import pytest
from dataclasses import FrozenInstanceError
from sentinel.model.action import Action, ActionType

DURATIONS = {
    "MONITOR": 1,
    "ANALYSE": 2,
    "DEPLOY_DECOY": 2,
    "REMOVE": 3,
    "RESTORE": 5,
    "BLOCK_TRAFFIC": 1,
    "ALLOW_TRAFFIC": 1,
    "SLEEP": 1,
}
TARGETLESS = [ActionType.MONITOR, ActionType.SLEEP]
TARGETED = [t for t in ActionType if t not in TARGETLESS]
HOST = "restricted_zone_a_subnet_user_host_0"


def test_there_are_eight_action_types():
    assert len(ActionType) == 8


@pytest.mark.parametrize("name,steps", DURATIONS.items())
def test_durations(name, steps):
    assert ActionType[name].steps() == steps


@pytest.mark.parametrize("t", TARGETLESS)
def test_targetless_actions_accept_no_target(t):
    assert Action(t).target is None


@pytest.mark.parametrize("t", TARGETLESS)
def test_targetless_actions_reject_a_target(t):
    with pytest.raises(ValueError):
        Action(t, HOST)


@pytest.mark.parametrize("t", TARGETED)
def test_targeted_actions_accept_a_name(t):
    assert Action(t, HOST).target == HOST


@pytest.mark.parametrize("t", TARGETED)
@pytest.mark.parametrize("bad", [None, "", 5])
def test_targeted_actions_reject_a_missing_or_bad_target(t, bad):
    with pytest.raises(ValueError):
        Action(t, bad)


def test_rejects_a_type_that_is_not_an_action_type():
    with pytest.raises(ValueError):
        Action("Sleep")


def test_action_is_immutable():
    a = Action(ActionType.ANALYSE, HOST)
    with pytest.raises(FrozenInstanceError):
        a.target = "other"


def test_equal_actions_are_equal_and_hashable():
    a, b = Action(ActionType.ANALYSE, HOST), Action(ActionType.ANALYSE, HOST)
    assert a == b and len({a, b}) == 1
    assert a != Action(ActionType.REMOVE, HOST)


def test_label_with_and_without_target():
    assert Action(ActionType.ANALYSE, "host_0").label() == "Analyse host_0"
    assert Action(ActionType.SLEEP).label() == "Sleep"