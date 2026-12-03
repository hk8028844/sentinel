"""Whitebox tests for representation exposure.

Nothing a caller holds, passes in or gets back may let them change an object's
internal state from outside the class.
"""

import dataclasses
from enum import Enum

import pytest

from sentinel.analysis.attack_paths import AttackPathFinder
from sentinel.model.action import Action, ActionType
from sentinel.model.finding import FileFinding
from sentinel.model.message import Message
from sentinel.model.observation import Observation
from sentinel.model.security_event import SecurityEvent
from sentinel.report.audit_log import AuditEntry
from sentinel.runner.action_catalog import ActionCatalog
from sentinel.runner.defender import Defender, Move, SleepPolicy
from sentinel.runner.observation_builder import ObservationBuilder

H = "restricted_zone_a_subnet_user_host_3"
A = "blue_agent_0"
LABELS = [f"Analyse {H}", f"Remove {H}", "Monitor", "Sleep"]
BITS = (False,) * 8

EVENT = SecurityEvent(step=1, host=H, local_ip="10.0.0.1", local_port=22)
FINDING = FileFinding(step=1, host=H, name="escalate.sh", path="/tmp/", density=0.9)
OBS = Observation(step=1, agent=A, phase=0, success="TRUE", last_action="Sleep",
                  events=(EVENT,), findings=(FINDING,), messages=(BITS,) * 4)
VALUE_OBJECTS = [
    Message("blue_agent_0", BITS),
    Action(ActionType.BLOCK_TRAFFIC, "a_subnet", "b_subnet"),
    EVENT,
    AttackPathFinder({"a": ["b"], "b": []}),
    FINDING,
    OBS,
    Move(3, Action(ActionType.SLEEP)),
    AuditEntry(step=1, agent=A, action=Action(ActionType.SLEEP), reason="No alerts"),
]


def is_immutable(value) -> bool:
    if value is None or isinstance(value, (str, int, float, bool, bytes, Enum)):
        return True
    if isinstance(value, (tuple, frozenset)):
        return all(is_immutable(v) for v in value)
    if dataclasses.is_dataclass(value) and value.__dataclass_params__.frozen:
        return all(is_immutable(getattr(value, f.name)) for f in dataclasses.fields(value))
    return False


# ---- value objects ---------------------------------------------------------------------------

@pytest.mark.parametrize("obj", VALUE_OBJECTS, ids=[type(o).__name__ for o in VALUE_OBJECTS])
def test_every_public_field_holds_only_immutable_data(obj):
    for field in dataclasses.fields(obj):
        assert is_immutable(getattr(obj, field.name)), f"{type(obj).__name__}.{field.name}"


@pytest.mark.parametrize("obj", VALUE_OBJECTS, ids=[type(o).__name__ for o in VALUE_OBJECTS])
def test_no_field_can_be_assigned(obj):
    for field in dataclasses.fields(obj):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(obj, field.name, getattr(obj, field.name))


def test_no_new_attribute_can_be_added():
    with pytest.raises(dataclasses.FrozenInstanceError):
        OBS.extra = 1


def test_observation_collections_cannot_be_changed_through_the_getters():
    with pytest.raises(TypeError):
        OBS.events[0] = EVENT
    with pytest.raises(TypeError):
        OBS.messages[0][0] = True
    with pytest.raises(AttributeError):
        OBS.findings.append(FINDING)
    with pytest.raises(AttributeError):
        OBS.events_on(H).append(EVENT)


def test_observation_rejects_a_list_instead_of_keeping_a_reference_to_it():
    events = [EVENT]
    with pytest.raises(ValueError):
        Observation(step=1, agent=A, phase=0, events=events)


def test_query_results_are_new_tuples_and_leave_the_observation_alone():
    before = (OBS.events, OBS.findings, OBS.messages)
    assert OBS.events_on(H) == OBS.events and OBS.findings_on(H) == OBS.findings
    OBS.alert_hosts()
    assert (OBS.events, OBS.findings, OBS.messages) == before


# ---- ActionCatalog ---------------------------------------------------------------------------

def test_catalog_copies_the_labels_it_is_given():
    labels = list(LABELS)
    catalog = ActionCatalog(labels)
    labels.clear()
    labels.append("Sleep")
    assert len(catalog) == 4
    assert catalog.is_valid(Action(ActionType.REMOVE, H))


def test_catalog_valid_actions_is_an_immutable_tuple():
    catalog = ActionCatalog(LABELS)
    actions = catalog.valid_actions()
    assert isinstance(actions, tuple)
    with pytest.raises(TypeError):
        actions[0] = Action(ActionType.SLEEP)
    assert catalog.valid_actions() == actions


def test_catalog_has_no_public_data_only_methods():
    public = {n for n in dir(ActionCatalog(LABELS)) if not n.startswith("_")}
    assert public == {"is_valid", "to_index", "index_or_sleep", "sleep_index", "valid_actions"}


# ---- ObservationBuilder ----------------------------------------------------------------------

def raw_alert():
    return {
        "success": "TRUE",
        "action": "Analyse x",
        "message": [[True] + [False] * 7 for _ in range(4)],
        H: {
            "Interface": [{"ip_address": "10.0.0.5"}],
            "Processes": [{"Connections": [{"local_address": "10.0.0.5", "local_port": 80}]}],
            "Files": [{"File Name": "escalate.sh", "Path": "/tmp/", "Density": 0.9}],
        },
    }


def test_observation_does_not_change_when_the_raw_dictionary_changes_afterwards():
    raw = raw_alert()
    obs = ObservationBuilder().build(raw, A, 5)
    snapshot = (obs.events, obs.findings, obs.messages, obs.last_action)
    raw["message"][0][0] = False
    raw[H]["Files"].clear()
    raw[H]["Processes"].clear()
    raw["action"] = "Sleep"
    raw.clear()
    assert (obs.events, obs.findings, obs.messages, obs.last_action) == snapshot
    assert len(obs.events) == 1 and len(obs.findings) == 1 and obs.messages[0][0] is True


def test_builder_does_not_change_the_raw_dictionary():
    raw = raw_alert()
    expected = raw_alert()
    ObservationBuilder().build(raw, A, 5)
    assert raw == expected


# ---- Defender --------------------------------------------------------------------------------

def test_defender_exposes_only_its_name_and_choose():
    d = Defender(A, ActionCatalog(LABELS), SleepPolicy())
    assert {n for n in dir(d) if not n.startswith("_")} == {"agent", "choose"}


def test_a_move_cannot_change_the_action_it_carries():
    d = Defender(A, ActionCatalog(LABELS), SleepPolicy())
    move = d.choose(Observation(step=1, agent=A, phase=0))
    with pytest.raises(dataclasses.FrozenInstanceError):
        move.action.target = "x"
    with pytest.raises(dataclasses.FrozenInstanceError):
        move.index = 0


def test_finder_copies_the_graph_and_nested_neighbor_lists():
    graph = {"a": ["b"], "b": ["c"], "c": []}
    finder = AttackPathFinder(graph)
    graph["a"].clear()
    graph["b"].append("a")
    graph.clear()
    assert finder.find_paths("a", "c") == (("a", "b", "c"),)


def test_finder_does_not_modify_or_retain_blocked_routes():
    graph = {"a": ["b"], "b": []}
    blocks = [["a", "b"]]
    finder = AttackPathFinder(graph)
    blocked_result = finder.find_paths("a", "b", blocks)
    assert graph == {"a": ["b"], "b": []}
    assert blocks == [["a", "b"]]
    blocks[0].clear()
    blocks.clear()
    assert blocked_result == ()
    assert finder.find_paths("a", "b", blocks) == (("a", "b"),)


def test_paths_are_immutable_and_do_not_change_after_other_searches():
    finder = AttackPathFinder({"a": ["b"], "b": []})
    paths = finder.find_paths("a", "b")
    with pytest.raises(TypeError):
        paths[0] = ("a",)
    with pytest.raises(TypeError):
        paths[0][0] = "other"
    assert finder.find_paths("b", "a") == ()
    assert paths == (("a", "b"),)
