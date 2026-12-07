"""EnvAdapter: a checked view of the CC4 wrapper (FR-01, FR-03).

The tests use FakeEnv, which has the same three methods as BlueFixedActionWrapper
(reset, step, action_labels) and answers in the same shapes, so no simulator is needed.

Partitions
----------
constructor : valid | env without a method | config that is not a ScenarioConfig
reset       : normal | empty observations | wrong shape | called again after an episode
step        : normal | before reset | after done | bad actions (missing, extra, bool, negative,
              float, not a mapping) | end of episode by terminated, by truncated, by the
              scenario's last step | malformed reply from the wrapper
labels      : known defender | unknown defender | before reset | wrapper returns a bare string
"""

import pytest

from sentinel.runner.env_adapter import EnvAdapter, StepOutput
from sentinel.runner.scenario_config import ScenarioConfig

NAMES = [f"blue_agent_{i}" for i in range(5)]
LABELS = ["Analyse some_host", "[Invalid] Analyse other_host", "Monitor", "Sleep"]


class FakeEnv:
    """Answers like BlueFixedActionWrapper. `length` is the step at which it reports truncation."""

    def __init__(self, names=NAMES, length=4, reward=-1, flag="trunc", only_agent=None):
        self.names, self.length, self.reward, self.flag = list(names), length, reward, flag
        self.only_agent = only_agent
        self.t = 0
        self.received = []
        self.resets = 0

    def reset(self):
        self.t = 0
        self.resets += 1
        return ({n: {"success": "UNKNOWN", "at": 0} for n in self.names},
                {n: {"action_mask": [True] * len(LABELS)} for n in self.names})

    def action_labels(self, agent):
        return list(LABELS)

    def step(self, actions):
        self.t += 1
        self.received.append(actions)
        over = self.t >= self.length
        flags = {n: over and (self.only_agent in (None, n)) for n in self.names}
        off = {n: False for n in self.names}
        return ({n: {"success": "TRUE", "at": self.t} for n in self.names},
                {n: self.reward for n in self.names},
                flags if self.flag == "term" else off,
                flags if self.flag == "trunc" else off,
                {n: {} for n in self.names})


def sleep(names=NAMES):
    return {n: 3 for n in names}


@pytest.fixture
def env():
    return FakeEnv()


@pytest.fixture
def adapter(env):
    a = EnvAdapter(env, ScenarioConfig(seed=1, steps=500))
    a.reset()
    return a


# ---- constructor ------------------------------------------------------------------------------

def test_a_new_adapter_has_no_episode(env):
    a = EnvAdapter(env, ScenarioConfig())
    assert a.agents() == () and a.steps_taken() == 0 and not a.is_done()


@pytest.mark.parametrize("missing", ["reset", "step", "action_labels"])
def test_rejects_an_env_without_a_method(missing):
    class Partial:
        pass
    for name in ("reset", "step", "action_labels"):
        if name != missing:
            setattr(Partial, name, lambda self, *a: None)
    with pytest.raises(ValueError):
        EnvAdapter(Partial(), ScenarioConfig())


@pytest.mark.parametrize("config", [None, 500, {"seed": 1}, "config"])
def test_rejects_a_config_that_is_not_a_scenario_config(env, config):
    with pytest.raises(ValueError):
        EnvAdapter(env, config)


# ---- reset ------------------------------------------------------------------------------------

def test_reset_returns_one_raw_observation_per_defender_and_sorts_the_names():
    shuffled = FakeEnv(names=["blue_agent_3", "blue_agent_0", "blue_agent_4", "blue_agent_1", "blue_agent_2"])
    a = EnvAdapter(shuffled, ScenarioConfig())
    raw = a.reset()
    assert a.agents() == tuple(NAMES)
    assert set(raw) == set(NAMES) and raw["blue_agent_2"]["success"] == "UNKNOWN"


def test_reset_gives_a_new_dictionary_each_time(env):
    a = EnvAdapter(env, ScenarioConfig())
    first = a.reset()
    first.clear()
    assert set(a.reset()) == set(NAMES)


def test_reset_starts_the_counters_at_zero(adapter):
    assert adapter.steps_taken() == 0 and not adapter.is_done()


@pytest.mark.parametrize("reply", [None, {}, ({}, {}), ("x", {}), ({"": {}}, {}), ([1], {}), (1, 2, 3)])
def test_reset_rejects_a_wrong_shaped_reply(reply):
    class Bad(FakeEnv):
        def reset(self):
            return reply
    with pytest.raises(ValueError):
        EnvAdapter(Bad(), ScenarioConfig()).reset()


def test_reset_after_an_episode_starts_a_new_one(env):
    a = EnvAdapter(env, ScenarioConfig())
    a.reset()
    while not a.is_done():
        a.step(sleep())
    assert a.steps_taken() == 4
    a.reset()
    assert a.steps_taken() == 0 and not a.is_done() and env.resets == 2
    a.step(sleep())
    assert a.steps_taken() == 1


# ---- step: the normal case --------------------------------------------------------------------

def test_step_passes_plain_integer_actions_to_the_wrapper(adapter, env):
    adapter.step({n: i for i, n in enumerate(NAMES)})
    assert env.received == [{n: i for i, n in enumerate(NAMES)}]
    assert all(type(v) is int for v in env.received[0].values())


def test_step_returns_raw_observations_rewards_and_done(adapter):
    out = adapter.step(sleep())
    assert isinstance(out, StepOutput)
    assert set(out.raw) == set(NAMES) and out.raw["blue_agent_0"]["at"] == 1
    assert out.rewards == {n: -1 for n in NAMES}
    assert out.done is False
    assert adapter.steps_taken() == 1


def test_the_result_dictionaries_are_new_each_step(adapter):
    out = adapter.step(sleep())
    out.raw.clear()
    out.rewards.clear()
    again = adapter.step(sleep())
    assert len(again.raw) == 5 and len(again.rewards) == 5


def test_the_order_of_the_actions_dictionary_does_not_matter(adapter, env):
    adapter.step({n: 3 for n in reversed(NAMES)})
    assert list(env.received[0]) == NAMES


def test_the_caller_dictionary_is_not_kept_or_changed(adapter, env):
    actions = sleep()
    adapter.step(actions)
    actions["blue_agent_0"] = 99
    assert env.received[0]["blue_agent_0"] == 3


# ---- step: the end of the episode -------------------------------------------------------------

@pytest.mark.parametrize("flag", ["trunc", "term"])
def test_done_when_the_wrapper_reports_truncation_or_termination(flag):
    a = EnvAdapter(FakeEnv(length=3, flag=flag), ScenarioConfig())
    a.reset()
    assert [a.step(sleep()).done for _ in range(3)] == [False, False, True]
    assert a.is_done() and a.steps_taken() == 3


def test_done_when_only_one_defender_reports_it():
    a = EnvAdapter(FakeEnv(length=2, only_agent="blue_agent_4"), ScenarioConfig())
    a.reset()
    a.step(sleep())
    assert a.step(sleep()).done is True


def test_done_at_the_last_step_of_the_scenario_even_if_the_wrapper_does_not_say_so():
    a = EnvAdapter(FakeEnv(length=10_000), ScenarioConfig(steps=5))
    a.reset()
    assert [a.step(sleep()).done for _ in range(4)] == [False, False, False, True]
    assert a.steps_taken() == 4 == ScenarioConfig(steps=5).last_step()


def test_a_full_episode_of_500_steps_ends_after_499_steps():
    a = EnvAdapter(FakeEnv(length=10_000), ScenarioConfig(steps=500))
    a.reset()
    while not a.is_done():
        a.step(sleep())
    assert a.steps_taken() == 499


def test_step_after_the_episode_is_over_is_rejected_and_does_not_reach_the_wrapper(env):
    a = EnvAdapter(env, ScenarioConfig())
    a.reset()
    while not a.is_done():
        a.step(sleep())
    calls = len(env.received)
    with pytest.raises(RuntimeError):
        a.step(sleep())
    assert len(env.received) == calls


# ---- step: rejected input ---------------------------------------------------------------------

def test_step_before_reset_is_rejected(env):
    with pytest.raises(RuntimeError):
        EnvAdapter(env, ScenarioConfig()).step(sleep())


@pytest.mark.parametrize("bad", [
    {}, None, [], "sleep", 5,
    {n: 3 for n in NAMES[:4]},
    {**{n: 3 for n in NAMES}, "blue_agent_9": 3},
    {**{n: 3 for n in NAMES}, "blue_agent_0": True},
    {**{n: 3 for n in NAMES}, "blue_agent_0": -1},
    {**{n: 3 for n in NAMES}, "blue_agent_0": 1.0},
    {**{n: 3 for n in NAMES}, "blue_agent_0": "3"},
    {**{n: 3 for n in NAMES}, "blue_agent_0": None},
])
def test_bad_actions_are_rejected_before_they_reach_the_wrapper(adapter, env, bad):
    with pytest.raises(ValueError):
        adapter.step(bad)
    assert env.received == [] and adapter.steps_taken() == 0 and not adapter.is_done()


@pytest.mark.parametrize("reply", [
    None, (), ({}, {}, {}, {}), "reply",
    ({n: {} for n in NAMES}, {n: 0 for n in NAMES}, {n: False for n in NAMES}, {n: False for n in NAMES}),
])
def test_a_malformed_wrapper_reply_closes_the_episode(reply):
    class Bad(FakeEnv):
        def step(self, actions):
            return reply
    a = EnvAdapter(Bad(), ScenarioConfig())
    a.reset()
    with pytest.raises(ValueError):
        a.step(sleep())
    assert a.is_done() and a.steps_taken() == 0
    with pytest.raises(RuntimeError):
        a.step(sleep())


def test_a_reply_missing_a_defender_is_malformed():
    class Short(FakeEnv):
        def step(self, actions):
            obs, rewards, term, trunc, info = super().step(actions)
            del rewards["blue_agent_1"]
            return obs, rewards, term, trunc, info
    a = EnvAdapter(Short(), ScenarioConfig())
    a.reset()
    with pytest.raises(ValueError):
        a.step(sleep())
    assert a.is_done()


def test_an_error_inside_the_wrapper_is_not_hidden_and_leaves_the_count_alone():
    class Boom(FakeEnv):
        def step(self, actions):
            raise KeyError("simulator failed")
    a = EnvAdapter(Boom(), ScenarioConfig())
    a.reset()
    with pytest.raises(KeyError):
        a.step(sleep())
    assert a.steps_taken() == 0


# ---- labels -----------------------------------------------------------------------------------

def test_labels_returns_a_new_tuple_of_strings(adapter):
    labels = adapter.labels("blue_agent_0")
    assert labels == tuple(LABELS) and isinstance(labels, tuple)


@pytest.mark.parametrize("bad", ["blue_agent_9", "", None, 0])
def test_labels_rejects_an_unknown_defender(adapter, bad):
    with pytest.raises(ValueError):
        adapter.labels(bad)


def test_labels_before_reset_is_rejected(env):
    with pytest.raises(RuntimeError):
        EnvAdapter(env, ScenarioConfig()).labels("blue_agent_0")


@pytest.mark.parametrize("bad", ["Sleep", [1, 2], [None]])
def test_labels_rejects_a_reply_that_is_not_a_list_of_strings(bad):
    class Odd(FakeEnv):
        def action_labels(self, agent):
            return bad
    a = EnvAdapter(Odd(), ScenarioConfig())
    a.reset()
    with pytest.raises(ValueError):
        a.labels("blue_agent_0")


# ---- exposure ---------------------------------------------------------------------------------

def test_the_adapter_exposes_only_its_methods(adapter):
    public = {n for n in dir(adapter) if not n.startswith("_")}
    assert public == {"reset", "agents", "labels", "step", "steps_taken", "is_done"}


def test_agents_is_an_immutable_tuple(adapter):
    names = adapter.agents()
    with pytest.raises(TypeError):
        names[0] = "x"


def test_step_output_cannot_be_reassigned(adapter):
    import dataclasses
    out = adapter.step(sleep())
    with pytest.raises(dataclasses.FrozenInstanceError):
        out.done = True


# ---- repeatability ----------------------------------------------------------------------------

def test_two_adapters_on_equal_fakes_give_equal_results():
    def run():
        a = EnvAdapter(FakeEnv(length=6, reward=-2), ScenarioConfig())
        a.reset()
        rewards = []
        while not a.is_done():
            rewards.append(tuple(sorted(a.step(sleep()).rewards.items())))
        return rewards
    assert run() == run()


# ---- checkRep (whitebox): breaking the rep from inside is noticed -----------------------------

CALLS = [
    ("reset", lambda a: a.reset()),
    ("agents", lambda a: a.agents()),
    ("labels", lambda a: a.labels("blue_agent_0")),
    ("step", lambda a: a.step(sleep())),
    ("steps_taken", lambda a: a.steps_taken()),
    ("is_done", lambda a: a.is_done()),
]
BREAKS = [
    ("negative step count", lambda a: setattr(a, "_steps", -1)),
    ("step count past the last step", lambda a: setattr(a, "_steps", 500)),
    ("done is not a bool", lambda a: setattr(a, "_done", 1)),
    ("agents not sorted", lambda a: setattr(a, "_agents", tuple(reversed(NAMES)))),
    ("episode not over at the last step", lambda a: (setattr(a, "_steps", 499), setattr(a, "_done", False))),
    ("steps without an episode", lambda a: (setattr(a, "_agents", ()), setattr(a, "_steps", 3))),
]


def test_a_sound_adapter_passes_check_rep(adapter):
    adapter.step(sleep())
    assert adapter._check_rep() is True


@pytest.mark.parametrize("break_name,breaker", BREAKS, ids=[b[0] for b in BREAKS])
@pytest.mark.parametrize("call_name,call", CALLS, ids=[c[0] for c in CALLS])
def test_every_public_method_notices_a_broken_rep(call_name, call, break_name, breaker):
    a = EnvAdapter(FakeEnv(length=1000), ScenarioConfig())
    a.reset()
    a.step(sleep())
    breaker(a)
    with pytest.raises(AssertionError):
        call(a)