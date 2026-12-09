"""StepPool: the defenders decide at the same time, with a timeout (FR-27).

Partitions
----------
constructor : workers (1 through 4, above 4, 0, negative, bool, float) | timeout (None, positive, 0, negative, bool, text)
choose_all  : serial (workers 1) | threaded | sorted result order | same Moves as a serial loop
              | mismatched keys | empty | a policy that raises | a slow policy (timeout)
              | closed pool
threads     : four decisions really overlap (barrier) | the calling thread is used when workers == 1
"""

import threading
import time

import pytest

from sentinel.model.action import Action, ActionType
from sentinel.model.observation import Observation
from sentinel.runner.action_catalog import ActionCatalog
from sentinel.runner.defender import Defender, Move
from sentinel.runner.step_pool import StepPool

NAMES = [f"blue_agent_{i}" for i in range(5)]
H0 = "restricted_zone_a_subnet_server_host_0"
LABELS = [f"Analyse {H0}", f"Remove {H0}", "Monitor", "Sleep"]
SLEEP = Action(ActionType.SLEEP)


class Fixed:
    def __init__(self, action=SLEEP):
        self.action = action

    def decide(self, observation):
        return self.action


class Hook:
    """A policy that runs a function when asked, then answers Sleep."""

    def __init__(self, hook):
        self.hook = hook

    def decide(self, observation):
        self.hook(observation)
        return SLEEP


def defenders(policy_for=lambda name: Fixed()):
    return {n: Defender(n, ActionCatalog(LABELS), policy_for(n)) for n in NAMES}


def observations(step=3):
    return {n: Observation(step=step, agent=n, phase=0) for n in NAMES}


@pytest.fixture
def pool():
    p = StepPool(workers=4, timeout=10)
    yield p
    p.close()


# ---- constructor ------------------------------------------------------------------------------

@pytest.mark.parametrize("workers", [1, 2, 3, 4])
def test_accepts_an_in_range_worker_count(workers):
    StepPool(workers=workers).close()


@pytest.mark.parametrize("workers", [0, -1, 5, 8, 1.0, 2.5, True, "2", None])
def test_rejects_a_bad_worker_count(workers):
    with pytest.raises(ValueError):
        StepPool(workers=workers)


@pytest.mark.parametrize("timeout", [None, 0.5, 1, 30])
def test_accepts_none_or_a_positive_timeout(timeout):
    StepPool(workers=2, timeout=timeout).close()


@pytest.mark.parametrize("timeout", [0, -1, 0.0, True, "5", [1]])
def test_rejects_a_bad_timeout(timeout):
    with pytest.raises(ValueError):
        StepPool(workers=2, timeout=timeout)


# ---- choose_all -------------------------------------------------------------------------------

@pytest.mark.parametrize("workers", [1, 2, 4])
def test_returns_one_move_per_defender_in_sorted_order(workers):
    p = StepPool(workers=workers)
    try:
        moves = p.choose_all(defenders(), observations())
    finally:
        p.close()
    assert list(moves) == NAMES
    assert all(isinstance(m, Move) and m.index == 3 for m in moves.values())


@pytest.mark.parametrize("workers", [1, 4])
def test_the_result_order_does_not_depend_on_the_order_of_the_input(workers):
    shuffled = ["blue_agent_3", "blue_agent_0", "blue_agent_4", "blue_agent_1", "blue_agent_2"]
    d = {n: defenders()[n] for n in shuffled}
    o = {n: observations()[n] for n in shuffled}
    p = StepPool(workers=workers)
    try:
        assert list(p.choose_all(d, o)) == NAMES
    finally:
        p.close()


def test_threaded_moves_equal_serial_moves_when_policies_differ():
    def policy_for(name):
        return Fixed(Action(ActionType.REMOVE, H0)) if name in ("blue_agent_1", "blue_agent_3") else Fixed()

    serial = StepPool(workers=1)
    threaded = StepPool(workers=4)
    try:
        a = serial.choose_all(defenders(policy_for), observations())
        b = threaded.choose_all(defenders(policy_for), observations())
    finally:
        serial.close()
        threaded.close()
    assert a == b
    assert [a[n].index for n in NAMES] == [3, 1, 3, 1, 3]


def test_each_defender_gets_its_own_observation(pool):
    seen = {}
    lock = threading.Lock()

    def hook(observation):
        with lock:
            seen[observation.agent] = observation.step

    pool.choose_all(defenders(lambda n: Hook(hook)), observations(step=9))
    assert seen == {n: 9 for n in NAMES}


def test_a_busy_defender_is_skipped_without_asking_its_policy(pool):
    asked = []
    obs = observations()
    obs["blue_agent_2"] = Observation(step=3, agent="blue_agent_2", phase=0, success="IN_PROGRESS")
    moves = pool.choose_all(defenders(lambda n: Hook(lambda o: asked.append(o.agent))), obs)
    assert moves["blue_agent_2"].skipped and "blue_agent_2" not in asked
    assert sorted(asked) == [n for n in NAMES if n != "blue_agent_2"]


@pytest.mark.parametrize("bad_defs,bad_obs", [
    ({}, {}),
    (None, observations()),
    (defenders(), None),
    (defenders(), {n: o for n, o in observations().items() if n != "blue_agent_4"}),
    ({n: d for n, d in defenders().items() if n != "blue_agent_0"}, observations()),
])
def test_rejects_empty_or_mismatched_inputs(pool, bad_defs, bad_obs):
    with pytest.raises(ValueError):
        pool.choose_all(bad_defs, bad_obs)


def test_the_caller_dictionaries_are_not_changed(pool):
    d, o = defenders(), observations()
    pool.choose_all(d, o)
    assert list(d) == NAMES and list(o) == NAMES


# ---- errors -----------------------------------------------------------------------------------

@pytest.mark.parametrize("workers", [1, 4])
def test_a_policy_error_is_raised_to_the_caller(workers):
    p = StepPool(workers=workers, timeout=10)
    try:
        with pytest.raises(ValueError):
            p.choose_all(defenders(lambda n: Fixed("not an action") if n == "blue_agent_3" else Fixed()), observations())
        moves = p.choose_all(defenders(), observations())      # the pool is still usable
        assert list(moves) == NAMES
    finally:
        p.close()


def test_the_first_error_in_sorted_order_is_the_one_raised(pool):
    def boom(message):
        def hook(observation):
            raise KeyError(message)
        return hook

    d = defenders(lambda n: Hook(boom(n)) if n in ("blue_agent_1", "blue_agent_4") else Fixed())
    with pytest.raises(KeyError) as info:
        pool.choose_all(d, observations())
    assert info.value.args == ("blue_agent_1",)


# ---- threads ----------------------------------------------------------------------------------

def test_four_decisions_overlap_and_the_fifth_also_finishes():
    """The first four policies wait for one another. This can only finish if four run
    at the same moment; one at a time, the first would wait forever (and fail after 5 s)."""
    barrier = threading.Barrier(4, timeout=5)
    p = StepPool(workers=4, timeout=10)
    try:
        policies = defenders(lambda n: Hook(lambda o: barrier.wait()) if n in NAMES[:4] else Fixed())
        moves = p.choose_all(policies, observations())
    finally:
        p.close()
    assert list(moves) == NAMES


def test_with_one_worker_the_decisions_run_in_the_calling_thread():
    threads = set()
    p = StepPool(workers=1)
    try:
        p.choose_all(defenders(lambda n: Hook(lambda o: threads.add(threading.current_thread()))), observations())
    finally:
        p.close()
    assert threads == {threading.current_thread()}


def test_with_several_workers_the_decisions_run_in_other_threads():
    threads = set()
    lock = threading.Lock()

    def hook(observation):
        with lock:
            threads.add(threading.current_thread())

    p = StepPool(workers=3, timeout=10)
    try:
        p.choose_all(defenders(lambda n: Hook(hook)), observations())
    finally:
        p.close()
    assert threading.current_thread() not in threads and threads


def test_many_steps_in_a_row_stay_consistent(pool):
    for step in range(200):
        moves = pool.choose_all(defenders(), observations(step))
        assert list(moves) == NAMES


# ---- timeout and closing ----------------------------------------------------------------------

def test_a_stuck_policy_times_out_and_closes_the_pool():
    release = threading.Event()
    p = StepPool(workers=4, timeout=0.3)
    started = time.monotonic()
    try:
        with pytest.raises(TimeoutError):
            p.choose_all(defenders(lambda n: Hook(lambda o: release.wait(10)) if n == "blue_agent_2" else Fixed()),
                         observations())
        assert time.monotonic() - started < 5            # it did not wait for the stuck policy
        with pytest.raises(RuntimeError):
            p.choose_all(defenders(), observations())    # the pool stays closed
        assert p._check_rep() is True
    finally:
        release.set()                                    # let the stuck thread finish
        p.close()


def test_a_fast_step_is_not_cut_off_by_the_timeout():
    p = StepPool(workers=4, timeout=5)
    try:
        assert list(p.choose_all(defenders(lambda n: Hook(lambda o: time.sleep(0.05))), observations())) == NAMES
    finally:
        p.close()


@pytest.mark.parametrize("workers", [1, 4])
def test_close_is_safe_to_repeat_and_blocks_later_use(workers):
    p = StepPool(workers=workers)
    p.close()
    p.close()
    with pytest.raises(RuntimeError):
        p.choose_all(defenders(), observations())


def test_the_pool_exposes_only_its_methods(pool):
    assert {n for n in dir(pool) if not n.startswith("_")} == {"choose_all", "close"}


# ---- checkRep (whitebox) ----------------------------------------------------------------------

CALLS = [
    ("choose_all", lambda p: p.choose_all(defenders(), observations())),
    ("close", lambda p: p.close()),
]
BREAKS = [
    ("zero workers", lambda p: setattr(p, "_workers", 0)),
    ("bad timeout", lambda p: setattr(p, "_timeout", -1)),
    ("closed is not a bool", lambda p: setattr(p, "_closed", 1)),
    ("open pool without executor", lambda p: setattr(p, "_executor", None)),
]


def test_a_sound_pool_passes_check_rep(pool):
    assert pool._check_rep() is True


@pytest.mark.parametrize("break_name,breaker", BREAKS, ids=[b[0] for b in BREAKS])
@pytest.mark.parametrize("call_name,call", CALLS, ids=[c[0] for c in CALLS])
def test_every_public_method_notices_a_broken_rep(call_name, call, break_name, breaker):
    p = StepPool(workers=3, timeout=5)
    executor = p._executor
    breaker(p)
    try:
        with pytest.raises(AssertionError):
            call(p)
    finally:
        executor.shutdown(wait=True)