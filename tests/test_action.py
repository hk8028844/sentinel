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
HOST_TYPES = [ActionType.ANALYSE, ActionType.DEPLOY_DECOY, ActionType.REMOVE, ActionType.RESTORE]
TRAFFIC_TYPES = [ActionType.BLOCK_TRAFFIC, ActionType.ALLOW_TRAFFIC]
HOST = "restricted_zone_a_subnet_user_host_0"
DEST = "restricted_zone_a_subnet"
SRC = "admin_network_subnet"


def test_there_are_eight_action_types():
    assert len(ActionType) == 8


@pytest.mark.parametrize("name,steps", DURATIONS.items())
def test_durations(name, steps):
    assert ActionType[name].steps() == steps


@pytest.mark.parametrize("t", TARGETLESS)
def test_targetless_actions_accept_no_target(t):
    a = Action(t)
    assert a.target is None and a.source is None


@pytest.mark.parametrize("t", TARGETLESS)
def test_targetless_actions_reject_a_target(t):
    with pytest.raises(ValueError):
        Action(t, HOST)


@pytest.mark.parametrize("t", TARGETLESS)
def test_targetless_actions_reject_a_source(t):
    with pytest.raises(ValueError):
        Action(t, None, SRC)


@pytest.mark.parametrize("t", HOST_TYPES)
def test_host_actions_accept_a_host(t):
    a = Action(t, HOST)
    assert a.target == HOST and a.source is None


@pytest.mark.parametrize("t", HOST_TYPES)
@pytest.mark.parametrize("bad", [None, "", 5])
def test_host_actions_reject_a_missing_or_bad_target(t, bad):
    with pytest.raises(ValueError):
        Action(t, bad)


@pytest.mark.parametrize("t", HOST_TYPES)
def test_host_actions_reject_a_source(t):
    with pytest.raises(ValueError):
        Action(t, HOST, SRC)


@pytest.mark.parametrize("t", TRAFFIC_TYPES)
def test_traffic_actions_accept_two_subnets(t):
    a = Action(t, DEST, SRC)
    assert a.target == DEST and a.source == SRC


@pytest.mark.parametrize("t", TRAFFIC_TYPES)
@pytest.mark.parametrize("bad", [None, "", 5])
def test_traffic_actions_reject_a_missing_or_bad_destination(t, bad):
    with pytest.raises(ValueError):
        Action(t, bad, SRC)


@pytest.mark.parametrize("t", TRAFFIC_TYPES)
@pytest.mark.parametrize("bad", [None, "", 5])
def test_traffic_actions_reject_a_missing_or_bad_source(t, bad):
    with pytest.raises(ValueError):
        Action(t, DEST, bad)


@pytest.mark.parametrize("t", TRAFFIC_TYPES)
def test_traffic_actions_reject_the_same_subnet_twice(t):
    with pytest.raises(ValueError):
        Action(t, DEST, DEST)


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
    assert Action(ActionType.BLOCK_TRAFFIC, DEST, SRC) != Action(ActionType.ALLOW_TRAFFIC, DEST, SRC)


def test_label_for_a_host_action():
    assert Action(ActionType.ANALYSE, "host_0").label() == "Analyse host_0"


def test_label_for_a_targetless_action():
    assert Action(ActionType.SLEEP).label() == "Sleep"


def test_label_for_a_traffic_action():
    assert Action(ActionType.BLOCK_TRAFFIC, DEST, SRC).label() == (
        "BlockTrafficZone restricted_zone_a_subnet <- admin_network_subnet"
    )