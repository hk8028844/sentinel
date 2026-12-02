"""Whitebox tests that checkRep really guards every public method.

Each test breaks the representation from the inside (something no caller can do) and
checks that the next public call fails an assertion instead of carrying on.
"""

import pytest

from sentinel.analysis.attack_paths import AttackPathFinder
from sentinel.model.action import Action, ActionType
from sentinel.model.finding import FileFinding
from sentinel.model.observation import Observation
from sentinel.model.security_event import SecurityEvent
from sentinel.runner.action_catalog import ActionCatalog
from sentinel.runner.defender import Defender, Move, SleepPolicy
from sentinel.runner.observation_builder import ObservationBuilder

H0 = "restricted_zone_a_subnet_server_host_0"
A = "blue_agent_0"
LABELS = [f"Analyse {H0}", f"Remove {H0}", "Monitor", "Sleep"]


def hack(obj, name, value):
    """Breaks a frozen object's rep, the way only code inside the class could."""
    object.__setattr__(obj, name, value)


# ---- a sound object passes -------------------------------------------------------------------

def test_sound_objects_pass_check_rep():
    event = SecurityEvent(step=1, host="h", local_ip="10.0.0.1")
    finding = FileFinding(step=1, host="h", name="a.sh", path="/tmp/", density=0.5)
    objects = [
        Action(ActionType.SLEEP),
        event,
        finding,
        Observation(step=1, agent=A, phase=0, events=(event,), findings=(finding,)),
        Move(3, Action(ActionType.SLEEP)),
        ActionCatalog(LABELS),
        Defender(A, ActionCatalog(LABELS), SleepPolicy()),
        ObservationBuilder(500),
        AttackPathFinder({"a": ["b"], "b": []}),
    ]
    for obj in objects:
        assert obj._check_rep() is True


# ---- ActionCatalog: every public method notices a broken rep ---------------------------------

CATALOG_CALLS = [
    lambda c: len(c),
    lambda c: c.is_valid(Action(ActionType.SLEEP)),
    lambda c: c.to_index(Action(ActionType.SLEEP)),
    lambda c: c.index_or_sleep(Action(ActionType.MONITOR)),
    lambda c: c.sleep_index(),
    lambda c: c.valid_actions(),
]
CATALOG_BREAKS = [
    ("sleep index points at the wrong label", lambda c: setattr(c, "_sleep", 0)),
    ("size too small for the indexes", lambda c: setattr(c, "_size", 1)),
    ("usable list lost an action", lambda c: setattr(c, "_usable", c._usable[:-1])),
    ("two actions share an index", lambda c: c._by_action.update({Action(ActionType.MONITOR): 3})),
    ("a key is not an Action", lambda c: c._by_action.update({"Sleep": 3})),
]


@pytest.mark.parametrize("call", CATALOG_CALLS, ids=range(len(CATALOG_CALLS)))
@pytest.mark.parametrize("name,breaker", CATALOG_BREAKS, ids=[n for n, _ in CATALOG_BREAKS])
def test_catalog_public_methods_assert_the_rep(name, breaker, call):
    catalog = ActionCatalog(LABELS)
    breaker(catalog)
    with pytest.raises(AssertionError):
        call(catalog)


# ---- Observation -----------------------------------------------------------------------------

OBS_CALLS = [
    lambda o: o.busy,
    lambda o: o.events_on("h"),
    lambda o: o.findings_on("h"),
    lambda o: o.alert_hosts(),
]
OBS_BREAKS = [("step", -1), ("phase", 7), ("success", "MAYBE"), ("events", [1]), ("findings", "x"),
              ("messages", ((True,),)), ("agent", "")]


@pytest.mark.parametrize("call", OBS_CALLS, ids=range(len(OBS_CALLS)))
@pytest.mark.parametrize("field,value", OBS_BREAKS)
def test_observation_public_methods_assert_the_rep(field, value, call):
    obs = Observation(step=1, agent=A, phase=0)
    hack(obs, field, value)
    with pytest.raises(AssertionError):
        call(obs)


# ---- Action ----------------------------------------------------------------------------------

@pytest.mark.parametrize("action,field,value", [
    (Action(ActionType.ANALYSE, H0), "target", None),
    (Action(ActionType.SLEEP), "source", "x"),
    (Action(ActionType.BLOCK_TRAFFIC, "a", "b"), "source", "a"),
])
def test_action_label_asserts_the_rep(action, field, value):
    hack(action, field, value)
    with pytest.raises(AssertionError):
        action.label()


# ---- Defender and ObservationBuilder ---------------------------------------------------------

@pytest.mark.parametrize("field,value", [("_agent", ""), ("_catalog", []), ("_policy", object())])
def test_defender_public_methods_assert_the_rep(field, value):
    d = Defender(A, ActionCatalog(LABELS), SleepPolicy())
    setattr(d, field, value)
    with pytest.raises(AssertionError):
        d.agent
    with pytest.raises(AssertionError):
        d.choose(Observation(step=1, agent=A, phase=0))


@pytest.mark.parametrize("value", [1, True, "500", None])
def test_builder_build_asserts_the_rep(value):
    b = ObservationBuilder(500)
    b._total_steps = value
    with pytest.raises(AssertionError):
        b.build({"success": "TRUE", "action": "Sleep"}, A, 1)


# ---- classes with no public method still check the rep when asked ----------------------------

@pytest.mark.parametrize("obj,field,value", [
    (SecurityEvent(step=1, host="h", local_ip="10.0.0.1"), "step", -1),
    (SecurityEvent(step=1, host="h", local_ip="10.0.0.1"), "local_ip", "nope"),
    (FileFinding(step=1, host="h", name="a.sh", path="/tmp/", density=0.5), "density", 2.0),
    (Move(3, Action(ActionType.SLEEP)), "index", -1),
])
def test_check_rep_catches_a_broken_value_object(obj, field, value):
    hack(obj, field, value)
    with pytest.raises(AssertionError):
        obj._check_rep()


# ---- DSL classes -----------------------------------------------------------------------------

from sentinel.dsl.policy_engine import PolicyEngine  # noqa: E402
from sentinel.dsl.policy_parser import ParseResult, PolicyIssue, PolicyParser  # noqa: E402
from sentinel.dsl.syntax_tree import ActionSpec, PhaseIs  # noqa: E402


def test_engine_decide_asserts_the_rep():
    policy = PolicyParser().parse("rule r: when not alert() do Sleep;")
    for field, value in [("_policy", None), ("_catalog", []), ("_ttl", 0), ("_ttl", True), ("_marks", {"h": {"nope"}})]:
        engine = PolicyEngine(policy, ActionCatalog(LABELS))
        setattr(engine, field, value)
        with pytest.raises(AssertionError):
            engine.decide(Observation(step=1, agent=A, phase=0))


def test_parse_result_ok_asserts_the_rep():
    result = ParseResult(PolicyParser().parse("rule r: when not alert() do Sleep;"))
    hack(result, "issues", ("x",))
    with pytest.raises(AssertionError):
        result.ok


@pytest.mark.parametrize("obj,field,value", [
    (PolicyIssue("syntax", 1, 0, "x"), "kind", "other"),
    (ActionSpec("Sleep"), "target", "host"),
    (PhaseIs(1), "phase", 9),
])
def test_check_rep_catches_a_broken_dsl_value_object(obj, field, value):
    hack(obj, field, value)
    with pytest.raises(AssertionError):
        obj._check_rep()


@pytest.mark.parametrize("links", [
    None, {}, [], (None,), (("a",),), (("a", (), "extra"),),
    (("", ()),), ((" ", ()),), ((1, ()),), (("a", ()), ("a", ())),
    (("a", []),), (("a", (None,)),), (("a", ([],)),),
    (("a", ("b", "b")), ("b", ())), (("a", ("missing",)),),
])
def test_attack_path_search_asserts_its_representation(links):
    finder = AttackPathFinder({"a": ["b"], "b": []})
    hack(finder, "_links", links)
    with pytest.raises(AssertionError):
        finder._check_rep()
    with pytest.raises(AssertionError):
        finder.find_paths("a", "b")
