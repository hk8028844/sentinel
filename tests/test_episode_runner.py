"""EpisodeRunner: plays a whole episode (FR-03, FR-15, FR-16, FR-22).

FakeSim has the three methods of BlueFixedActionWrapper and answers in the same shapes, so
no simulator is needed. It can report an alert for one defender at one step and a busy
defender (success IN_PROGRESS) at chosen steps.

Partitions
----------
constructor : valid | env without a method | bad config | bad factory | bad audit log
run         : Sleep baseline | a policy that acts | an unusable action | a busy defender
              | an alert | a policy that returns the wrong thing | rewards that differ
              | the simulator ending early | a second episode on the same runner
audit log   : off | on (count, order, reasons)
result      : fields | sent counts | immutability | bad fields
"""

import dataclasses

import pytest

from sentinel.model.action import Action, ActionType
from sentinel.model.mission_phase import mission_phase
from sentinel.report.audit_log import AuditLog
from sentinel.runner.action_catalog import ActionCatalog
from sentinel.runner.defender import SleepPolicy
from sentinel.runner.episode_runner import (
    REASON_BUSY, REASON_POLICY, REASON_REPLACED, EpisodeResult, EpisodeRunner,
)
from sentinel.runner.scenario_config import ScenarioConfig

NAMES = [f"blue_agent_{i}" for i in range(5)]
H0 = "restricted_zone_a_subnet_server_host_0"
H3 = "restricted_zone_a_subnet_server_host_3"
LABELS = [f"Analyse {H0}", f"[Invalid] Analyse {H3}", f"Remove {H0}", "Monitor", "Sleep"]
SLEEP_INDEX, REMOVE_INDEX = 4, 2
BITS = [[False] * 8 for _ in range(4)]
SLEEP = Action(ActionType.SLEEP)


def alert_entry(host):
    return {"Interface": [{"ip_address": "10.0.26.10"}],
            "Processes": [{"Connections": [{"local_address": "10.0.26.10", "local_port": 22}]}],
            "System info": {"Hostname": host}}


class FakeSim:
    """`length`: the step at which it reports the end. `busy`: {agent: steps whose observation
    says IN_PROGRESS}. `alerts`: {(agent, step): host}. `uneven`: give one defender another reward."""

    def __init__(self, length=6, reward=-1, busy=None, alerts=None, uneven=False):
        self.length, self.reward = length, reward
        self.busy, self.alerts, self.uneven = busy or {}, alerts or {}, uneven
        self.t = 0
        self.received = []
        self.resets = 0

    def reset(self):
        self.t = 0
        self.resets += 1
        return ({n: {"success": "UNKNOWN"} for n in NAMES}, {n: {} for n in NAMES})

    def action_labels(self, agent):
        return list(LABELS)

    def _raw(self, agent):
        raw = {"action": "Sleep", "message": BITS,
               "success": "IN_PROGRESS" if self.t in self.busy.get(agent, ()) else "TRUE"}
        if (agent, self.t) in self.alerts:
            host = self.alerts[(agent, self.t)]
            raw[host] = alert_entry(host)
        return raw

    def step(self, actions):
        self.t += 1
        self.received.append(dict(actions))
        over = self.t >= self.length
        rewards = {n: self.reward for n in NAMES}
        if self.uneven:
            rewards["blue_agent_3"] = self.reward - 1
        return ({n: self._raw(n) for n in NAMES}, rewards,
                {n: False for n in NAMES}, {n: over for n in NAMES}, {n: {} for n in NAMES})


class Spy:
    """A policy that records what it was shown and answers from a function."""

    def __init__(self, answer=None):
        self.answer = answer or (lambda obs: SLEEP)
        self.seen = []

    def decide(self, observation):
        self.seen.append(observation)
        return self.answer(observation)


class Factory:
    """A policy factory that remembers every policy and catalog it made."""

    def __init__(self, make=None):
        self.make = make or (lambda agent: Spy())
        self.made = []

    def __call__(self, agent, catalog):
        policy = self.make(agent)
        self.made.append((agent, catalog, policy))
        return policy

    def policy(self, agent, episode=0):
        return [p for a, _, p in self.made if a == agent][episode]


def sleepers():
    return lambda agent, catalog: SleepPolicy()


def runner(sim=None, factory=None, audit=None, steps=500, seed=1234):
    return EpisodeRunner(sim or FakeSim(), ScenarioConfig(seed=seed, steps=steps), factory or sleepers(), audit)


# ---- constructor ------------------------------------------------------------------------------

def test_a_new_runner_has_played_nothing():
    sim = FakeSim()
    runner(sim)
    assert sim.resets == 0 and sim.received == []


def test_rejects_an_env_without_a_method():
    with pytest.raises(ValueError):
        EpisodeRunner(object(), ScenarioConfig(), sleepers())


@pytest.mark.parametrize("config", [None, 500, {"seed": 1}])
def test_rejects_a_bad_config(config):
    with pytest.raises(ValueError):
        EpisodeRunner(FakeSim(), config, sleepers())


@pytest.mark.parametrize("factory", [None, "policy", 5])
def test_rejects_a_factory_that_is_not_callable(factory):
    with pytest.raises(ValueError):
        EpisodeRunner(FakeSim(), ScenarioConfig(), factory)


@pytest.mark.parametrize("audit", ["log", [], 5])
def test_rejects_an_audit_log_that_is_not_an_audit_log(audit):
    with pytest.raises(ValueError):
        EpisodeRunner(FakeSim(), ScenarioConfig(), sleepers(), audit)


# ---- the Sleep baseline -----------------------------------------------------------------------

def test_sleep_baseline_result():
    sim = FakeSim(length=6, reward=-1)
    result = runner(sim, seed=77).run()
    assert result.seed == 77 and result.steps == 6
    assert result.team_total == -6          # counted once, not five times
    assert result.team_history == (-1.0,) * 6
    assert result.sent == (("SLEEP", 30),)
    assert result.replaced == 0 and result.skipped == 0
    assert result.count(ActionType.SLEEP) == 30 and result.count(ActionType.REMOVE) == 0


def test_sleep_baseline_sends_the_sleep_number_to_every_defender_every_step():
    sim = FakeSim(length=6)
    runner(sim).run()
    assert sim.received == [{n: SLEEP_INDEX for n in NAMES}] * 6


def test_the_episode_ends_when_the_simulator_says_so():
    sim = FakeSim(length=3)
    assert runner(sim).run().steps == 3


def test_the_episode_ends_at_the_scenario_last_step_if_the_simulator_does_not_say_so():
    sim = FakeSim(length=10_000)
    result = runner(sim, steps=8).run()
    assert result.steps == 7 == ScenarioConfig(steps=8).last_step()


# ---- a policy that acts -----------------------------------------------------------------------

def test_a_policy_decision_becomes_the_wrapper_action_number():
    def make(agent):
        first = {"done": False}

        def answer(obs):
            if agent == "blue_agent_0" and not first["done"]:
                first["done"] = True
                return Action(ActionType.REMOVE, H0)
            return SLEEP
        return Spy(answer)

    sim = FakeSim(length=4)
    result = runner(sim, Factory(make)).run()
    assert sim.received[0]["blue_agent_0"] == REMOVE_INDEX
    assert all(sim.received[0][n] == SLEEP_INDEX for n in NAMES[1:])
    assert all(step["blue_agent_0"] == SLEEP_INDEX for step in sim.received[1:])
    assert result.count(ActionType.REMOVE) == 1 and result.count(ActionType.SLEEP) == 19


def test_an_unusable_action_is_replaced_by_sleep_and_counted():
    factory = Factory(lambda agent: Spy(lambda obs: Action(ActionType.ANALYSE, H3)) if agent == "blue_agent_2" else Spy())
    sim = FakeSim(length=4)
    result = runner(sim, factory).run()
    assert all(step["blue_agent_2"] == SLEEP_INDEX for step in sim.received)
    assert result.replaced == 4 and result.skipped == 0
    assert result.count(ActionType.ANALYSE) == 0 and result.count(ActionType.SLEEP) == 20


def test_a_busy_defender_is_skipped_and_its_policy_is_not_asked():
    sim = FakeSim(length=6, busy={"blue_agent_0": {1, 2}})
    factory = Factory()
    result = runner(sim, factory).run()
    assert result.skipped == 2 and result.replaced == 0
    assert len(factory.policy("blue_agent_0").seen) == 6 - 2
    assert len(factory.policy("blue_agent_1").seen) == 6


# ---- what the policies see --------------------------------------------------------------------

def test_policies_see_the_step_the_agent_and_the_phase():
    factory = Factory()
    runner(FakeSim(length=5), factory, steps=6).run()
    for agent in NAMES:
        seen = factory.policy(agent).seen
        assert [o.step for o in seen] == [0, 1, 2, 3, 4]
        assert all(o.agent == agent for o in seen)
        assert [o.phase for o in seen] == [mission_phase(s, 6) for s in range(5)]


def test_an_alert_reaches_only_the_defender_that_got_it():
    sim = FakeSim(length=5, alerts={("blue_agent_1", 2): H0})
    factory = Factory()
    runner(sim, factory).run()
    seen = {o.step: o for o in factory.policy("blue_agent_1").seen}
    assert [e.host for e in seen[2].events] == [H0] and seen[2].events[0].local_port == 22
    assert seen[1].events == () and seen[3].events == ()
    assert all(o.events == () for o in factory.policy("blue_agent_0").seen)


def test_the_first_observation_is_the_reset_view_and_has_no_events():
    factory = Factory()
    runner(FakeSim(length=3, alerts={("blue_agent_0", 0): H0}), factory).run()
    assert factory.policy("blue_agent_0").seen[0].step == 0
    assert factory.policy("blue_agent_0").seen[0].events == ()


# ---- factories and catalogs -------------------------------------------------------------------

def test_the_factory_gets_each_defender_name_in_sorted_order_with_its_own_catalog():
    factory = Factory()
    runner(FakeSim(length=2), factory).run()
    assert [a for a, _, _ in factory.made] == NAMES
    assert all(isinstance(c, ActionCatalog) and c.sleep_index() == SLEEP_INDEX for _, c, _ in factory.made)


def test_a_second_run_starts_fresh_with_new_policies():
    sim = FakeSim(length=4)
    factory = Factory()
    r = runner(sim, factory)
    first, second = r.run(), r.run()
    assert sim.resets == 2 and len(factory.made) == 10
    assert first == second
    for agent in NAMES:
        for episode in (0, 1):
            assert [o.step for o in factory.policy(agent, episode).seen] == [0, 1, 2, 3]


# ---- audit log --------------------------------------------------------------------------------

def test_every_decision_is_recorded_in_step_then_defender_order():
    audit = AuditLog()
    runner(FakeSim(length=4), audit=audit).run()
    entries = audit.entries()
    assert len(entries) == 5 * 4
    assert [(e.step, e.agent) for e in entries] == [(s, n) for s in range(4) for n in NAMES]
    assert all(e.reason == REASON_POLICY and not e.replaced and not e.skipped for e in entries)
    assert all(e.action == SLEEP and e.sent_action == SLEEP for e in entries)


def test_audit_entries_tell_replaced_and_skipped_decisions_apart():
    audit = AuditLog()
    asked = Action(ActionType.ANALYSE, H3)
    factory = Factory(lambda agent: Spy(lambda obs: asked) if agent == "blue_agent_2" else Spy())
    runner(FakeSim(length=4, busy={"blue_agent_0": {1}}), factory, audit).run()
    entries = audit.entries()
    replaced = [e for e in entries if e.replaced]
    skipped = [e for e in entries if e.skipped]
    assert len(replaced) == 4 and all(e.agent == "blue_agent_2" and e.action == asked
                                      and e.reason == REASON_REPLACED and e.sent_action == SLEEP for e in replaced)
    assert [(e.agent, e.step, e.reason) for e in skipped] == [("blue_agent_0", 1, REASON_BUSY)]


def test_the_audit_log_is_optional():
    assert runner(FakeSim(length=3), audit=None).run().steps == 3


def test_audit_logs_of_two_equal_runs_are_equal():
    logs = []
    for _ in range(2):
        audit = AuditLog()
        runner(FakeSim(length=5, alerts={("blue_agent_1", 2): H0}), audit=audit).run()
        logs.append(audit.entries())
    assert logs[0] == logs[1]


# ---- broken collaborators ---------------------------------------------------------------------

def test_a_policy_that_does_not_return_an_action_is_rejected():
    with pytest.raises(ValueError):
        runner(FakeSim(), Factory(lambda agent: Spy(lambda obs: "Sleep"))).run()


def test_rewards_that_differ_between_defenders_are_rejected():
    with pytest.raises(ValueError):
        runner(FakeSim(uneven=True)).run()


# ---- repeatability and exposure ---------------------------------------------------------------

def test_two_runners_on_equal_sims_give_equal_results():
    def play():
        return runner(FakeSim(length=7, reward=-3, alerts={("blue_agent_4", 3): H0})).run()
    assert play() == play()


def test_the_runner_exposes_only_run():
    assert {n for n in dir(runner()) if not n.startswith("_")} == {"run"}


def test_a_broken_rep_is_noticed_by_run():
    r = runner()
    r._factory = None
    with pytest.raises(AssertionError):
        r.run()


# ---- EpisodeResult ----------------------------------------------------------------------------

def good(**changes):
    fields = dict(seed=1, steps=2, team_total=-3.0, team_history=(-1.0, -2.0),
                  sent=(("REMOVE", 1), ("SLEEP", 9)), replaced=1, skipped=2)
    fields.update(changes)
    return EpisodeResult(**fields)


def test_a_good_result_keeps_its_fields_and_counts_types():
    r = good()
    assert (r.seed, r.steps, r.team_total) == (1, 2, -3.0)
    assert r.count(ActionType.REMOVE) == 1 and r.count(ActionType.SLEEP) == 9 and r.count(ActionType.RESTORE) == 0


def test_a_result_is_immutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        good().steps = 5


def test_count_rejects_something_that_is_not_an_action_type():
    with pytest.raises(ValueError):
        good().count("REMOVE")


@pytest.mark.parametrize("changes", [
    {"seed": -1}, {"seed": True}, {"seed": 1.5},
    {"steps": -1}, {"steps": 3},                          # history has 2 values
    {"team_history": [-1.0, -2.0]}, {"team_history": (-1, -2.0)},
    {"team_total": -2.0}, {"team_total": -3},             # wrong sum / not a float
    {"sent": [("SLEEP", 9)]}, {"sent": (("SLEEP", 0),)}, {"sent": (("SLEEP", 9), ("REMOVE", 1))},
    {"sent": (("SLEEP", 5), ("SLEEP", 4))}, {"sent": ((1, 9),)},
    {"replaced": -1}, {"skipped": True}, {"replaced": 11}, {"skipped": 11},
])
def test_a_result_with_a_broken_field_is_rejected(changes):
    with pytest.raises(ValueError):
        good(**changes)

# ---- threads (FR-21): the result does not depend on how many threads decide -------------------

def threaded(sim, factory=None, audit=None, workers=4, timeout=10, steps=500):
    return EpisodeRunner(sim, ScenarioConfig(seed=1234, steps=steps), factory or sleepers(), audit,
                         workers=workers, timeout=timeout)


def acting_factory():
    """Policies that remove on alert, so that moves, busy steps and audit entries all vary."""
    def make(agent):
        return Spy(lambda obs: Action(ActionType.REMOVE, H0) if obs.events else SLEEP)
    return Factory(make)


def lively_sim():
    return FakeSim(length=40, busy={"blue_agent_0": {3, 4}, "blue_agent_3": {10}},
                   alerts={("blue_agent_1", 5): H0, ("blue_agent_2", 5): H0, ("blue_agent_1", 20): H0})


def test_four_threads_give_exactly_the_same_result_and_audit_log_as_no_threads():
    serial_audit, threaded_audit = AuditLog(), AuditLog()
    serial = EpisodeRunner(lively_sim(), ScenarioConfig(seed=1234, steps=500), acting_factory(), serial_audit).run()
    parallel = threaded(lively_sim(), acting_factory(), threaded_audit).run()
    assert serial == parallel
    assert serial_audit.entries() == threaded_audit.entries()
    assert serial.count(ActionType.REMOVE) > 0 and serial.skipped > 0      # the comparison is not trivial


@pytest.mark.parametrize("workers", [1, 2, 3, 4])
def test_every_worker_count_gives_the_same_result(workers):
    baseline = EpisodeRunner(lively_sim(), ScenarioConfig(seed=1234, steps=500), acting_factory()).run()
    assert threaded(lively_sim(), acting_factory(), workers=workers).run() == baseline


def test_repeated_threaded_runs_always_agree():
    results = {threaded(lively_sim(), acting_factory()).run() for _ in range(15)}
    assert len(results) == 1


def test_threaded_policies_still_see_every_step_in_order():
    factory = Factory()
    threaded(FakeSim(length=6), factory).run()
    for agent in NAMES:
        assert [o.step for o in factory.policy(agent).seen] == [0, 1, 2, 3, 4, 5]


@pytest.mark.parametrize("workers", [0, -1, 5, 8, 2.0, True, None])
def test_rejects_a_bad_worker_count(workers):
    with pytest.raises(ValueError):
        EpisodeRunner(FakeSim(), ScenarioConfig(), sleepers(), workers=workers)


@pytest.mark.parametrize("timeout", [0, -1, True, "5"])
def test_rejects_a_bad_timeout(timeout):
    with pytest.raises(ValueError):
        EpisodeRunner(FakeSim(), ScenarioConfig(), sleepers(), timeout=timeout)


def test_a_stuck_policy_raises_timeout_error_and_the_runner_stays_usable():
    import threading
    release = threading.Event()

    def stuck(agent):
        if agent == "blue_agent_4":
            return Spy(lambda obs: release.wait(10) and SLEEP)
        return Spy()

    try:
        with pytest.raises(TimeoutError):
            threaded(FakeSim(length=5), Factory(stuck), timeout=0.3).run()
    finally:
        release.set()
    assert threaded(FakeSim(length=5)).run().steps == 5          # a new run works


def test_an_error_in_a_threaded_policy_reaches_the_caller():
    with pytest.raises(ValueError):
        threaded(FakeSim(), Factory(lambda agent: Spy(lambda obs: "Sleep"))).run()


def test_the_runner_really_decides_in_worker_threads_when_asked_to():
    import threading
    used = set()
    lock = threading.Lock()

    def make(agent):
        def answer(obs):
            with lock:
                used.add(threading.current_thread())
            return SLEEP
        return Spy(answer)

    threaded(FakeSim(length=4), Factory(make), workers=3).run()
    assert threading.current_thread() not in used
    EpisodeRunner(FakeSim(length=4), ScenarioConfig(), Factory(make)).run()    # workers=1: calling thread
    assert threading.current_thread() in used


def _pool_threads():
    import threading
    return [t for t in threading.enumerate() if t.name.startswith("sentinel-step") and t.is_alive()]


def test_no_worker_thread_is_left_behind_after_a_run_or_after_an_error():
    import time
    before = len(_pool_threads())
    threaded(FakeSim(length=5), workers=4).run()
    with pytest.raises(ValueError):
        threaded(FakeSim(), Factory(lambda agent: Spy(lambda obs: "Sleep")), workers=4).run()
    deadline = time.monotonic() + 3
    while len(_pool_threads()) > before and time.monotonic() < deadline:
        time.sleep(0.05)
    assert len(_pool_threads()) == before