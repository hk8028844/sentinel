"""MessageBus: two-phase, thread-safe message exchange (FR-14, FR-21).

Partitions
----------
post     : first post | second post by the same sender | non-Message
inbox    : before any advance | after advance | own message excluded | order by sender
           | unknown receiver | staged messages hidden | older messages dropped
advance  : publishes everything staged at once | an empty step clears the inbox
threads  : concurrent posts by different senders | concurrent posts by the SAME sender
           | readers during a step | a full multi-step run with barriers (no lost message)
"""

import threading

import pytest

from sentinel.comm.message_bus import MessageBus
from sentinel.model.message import BLUE_AGENTS, Message

A0, A1, A2, A3, A4 = BLUE_AGENTS


def msg(sender, ones=()):
    bits = [False] * 8
    for i in ones:
        bits[i] = True
    return Message(sender, tuple(bits))


@pytest.fixture
def bus():
    return MessageBus()


# ---- a new bus --------------------------------------------------------------------------------

def test_a_new_bus_is_empty(bus):
    assert bus.steps() == 0 and bus.pending() == 0
    assert all(bus.inbox(a) == () for a in BLUE_AGENTS)


# ---- two phases -------------------------------------------------------------------------------

def test_a_posted_message_is_not_visible_until_advance(bus):
    bus.post(msg(A0, [0]))
    assert bus.pending() == 1
    assert bus.inbox(A1) == ()
    bus.advance()
    assert bus.inbox(A1) == (msg(A0, [0]),)
    assert bus.pending() == 0 and bus.steps() == 1


def test_a_sender_never_receives_its_own_message(bus):
    bus.post(msg(A2, [1]))
    bus.advance()
    assert bus.inbox(A2) == ()
    assert all(bus.inbox(a) == (msg(A2, [1]),) for a in (A0, A1, A3, A4))


def test_inbox_is_ordered_by_sender_not_by_posting_order(bus):
    for sender in (A4, A1, A3):
        bus.post(msg(sender, [BLUE_AGENTS.index(sender)]))
    bus.advance()
    assert [m.sender for m in bus.inbox(A0)] == [A1, A3, A4]


def test_messages_last_one_step_only(bus):
    bus.post(msg(A0, [0]))
    bus.advance()
    assert bus.inbox(A1) == (msg(A0, [0]),)
    bus.advance()                                   # nobody posted in step 2
    assert bus.inbox(A1) == ()
    assert bus.steps() == 2


def test_the_newest_step_replaces_the_older_one(bus):
    bus.post(msg(A0, [0]))
    bus.advance()
    bus.post(msg(A0, [7]))
    bus.advance()
    assert bus.inbox(A1) == (msg(A0, [7]),)


def test_an_all_zero_message_is_still_delivered(bus):
    bus.post(msg(A3))
    bus.advance()
    assert bus.inbox(A0) == (msg(A3),)


def test_each_sender_can_post_once_per_step_but_again_in_the_next(bus):
    bus.post(msg(A0, [0]))
    with pytest.raises(ValueError):
        bus.post(msg(A0, [1]))
    assert bus.pending() == 1                       # the rejected post changed nothing
    bus.advance()
    bus.post(msg(A0, [1]))                          # a new step: allowed again
    assert bus.pending() == 1


# ---- bad input --------------------------------------------------------------------------------

@pytest.mark.parametrize("bad", [None, "hello", 5, (A0, (False,) * 8), [True] * 8])
def test_post_rejects_something_that_is_not_a_message(bus, bad):
    with pytest.raises(ValueError):
        bus.post(bad)
    assert bus.pending() == 0


@pytest.mark.parametrize("bad", ["", "blue_agent_5", "red_agent_0", None, 0])
def test_inbox_rejects_an_unknown_receiver(bus, bad):
    with pytest.raises(ValueError):
        bus.inbox(bad)


# ---- exposure ---------------------------------------------------------------------------------

def test_inbox_returns_a_new_immutable_tuple(bus):
    bus.post(msg(A0, [0]))
    bus.advance()
    first = bus.inbox(A1)
    assert isinstance(first, tuple)
    with pytest.raises(TypeError):
        first[0] = None
    bus.advance()
    assert first == (msg(A0, [0]),)                 # an old snapshot does not change
    assert bus.inbox(A1) == ()


def test_the_bus_exposes_only_its_methods(bus):
    assert {n for n in dir(bus) if not n.startswith("_")} == {"post", "inbox", "advance", "steps", "pending"}


# ---- checkRep (whitebox): breaking the rep from inside is noticed -----------------------------

CALLS = [
    ("post", lambda b: b.post(msg(A4, [2]))),
    ("inbox", lambda b: b.inbox(A0)),
    ("advance", lambda b: b.advance()),
    ("steps", lambda b: b.steps()),
    ("pending", lambda b: b.pending()),
]
BREAKS = [
    ("negative advance count", lambda b: setattr(b, "_advances", -1)),
    ("advance count is a bool", lambda b: setattr(b, "_advances", True)),
    ("staged under the wrong sender", lambda b: b._staged.__setitem__(A1, msg(A2))),
    ("unknown defender in delivered", lambda b: b._delivered.__setitem__("blue_agent_9", msg(A0))),
    ("a delivered value is not a Message", lambda b: b._delivered.__setitem__(A3, "x")),
    ("delivered before the first advance", lambda b: (setattr(b, "_advances", 0), b._delivered.__setitem__(A3, msg(A3)))),
]


def test_a_sound_bus_passes_check_rep(bus):
    bus.post(msg(A0, [0]))
    bus.advance()
    assert bus._check_rep() is True


@pytest.mark.parametrize("break_name,breaker", BREAKS, ids=[b[0] for b in BREAKS])
@pytest.mark.parametrize("call_name,call", CALLS, ids=[c[0] for c in CALLS])
def test_every_public_method_notices_a_broken_rep(call_name, call, break_name, breaker):
    bus = MessageBus()
    bus.post(msg(A0, [0]))
    bus.advance()
    breaker(bus)
    with pytest.raises(AssertionError):
        call(bus)


# ---- threads ----------------------------------------------------------------------------------

def run_threads(targets):
    errors = []

    def wrap(fn):
        def go():
            try:
                fn()
            except BaseException as exc:            # noqa: BLE001 - report to the main thread
                errors.append(exc)
        return go

    threads = [threading.Thread(target=wrap(t)) for t in targets]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=20)
    assert not any(t.is_alive() for t in threads), "a thread is stuck"
    return errors


def test_concurrent_posts_by_different_senders_are_all_kept(bus):
    barrier = threading.Barrier(5)

    def sender(name):
        def go():
            barrier.wait(timeout=10)
            bus.post(msg(name, [BLUE_AGENTS.index(name)]))
        return go

    assert run_threads([sender(a) for a in BLUE_AGENTS]) == []
    assert bus.pending() == 5
    bus.advance()
    assert [m.sender for m in bus.inbox(A0)] == [A1, A2, A3, A4]


def test_when_one_sender_posts_from_many_threads_exactly_one_post_wins(bus):
    barrier = threading.Barrier(12)
    outcomes = []

    def poster(i):
        def go():
            barrier.wait(timeout=10)
            try:
                bus.post(msg(A0, [i % 8]))
                outcomes.append("ok")
            except ValueError:
                outcomes.append("rejected")
        return go

    assert run_threads([poster(i) for i in range(12)]) == []
    assert outcomes.count("ok") == 1 and outcomes.count("rejected") == 11
    assert bus.pending() == 1


def test_a_full_multi_step_run_loses_no_message_and_every_reader_sees_the_same_thing():
    """Five defender threads, 200 steps. In every step each defender reads the inbox from the
    previous step, then posts. One thread advances the bus between two barriers. If the bus
    were not atomic, a reader could see a half-published step."""
    bus = MessageBus()
    steps = 200
    start_of_step, posted = threading.Barrier(5), threading.Barrier(5)
    seen = {a: [] for a in BLUE_AGENTS}

    def defender(name):
        index = BLUE_AGENTS.index(name)

        def go():
            for step in range(steps):
                seen[name].append(tuple(m.sender for m in bus.inbox(name)) +
                                  tuple(m.payload.index(True) for m in bus.inbox(name)))
                bus.post(msg(name, [(index + step) % 8]))
                if posted.wait(timeout=10) == 0:     # exactly one thread advances
                    bus.advance()
                start_of_step.wait(timeout=10)
        return go

    assert run_threads([defender(a) for a in BLUE_AGENTS]) == []
    assert bus.steps() == steps
    for name in BLUE_AGENTS:
        others = [a for a in BLUE_AGENTS if a != name]
        assert seen[name][0] == ()                    # nothing before the first advance
        for step in range(1, steps):
            expected_senders = tuple(others)
            expected_bits = tuple((BLUE_AGENTS.index(o) + step - 1) % 8 for o in others)
            assert seen[name][step] == expected_senders + expected_bits, (name, step)


def test_readers_never_see_a_partly_published_step():
    """One thread keeps advancing while four read. Every snapshot must be all-or-nothing:
    either empty or all four other senders, all from the same step."""
    bus = MessageBus()
    stop = threading.Event()
    bad = []

    def writer():
        for step in range(300):
            for index, name in enumerate(BLUE_AGENTS):
                bus.post(msg(name, [step % 8]))
            bus.advance()
        stop.set()

    def reader():
        while not stop.is_set():
            snapshot = bus.inbox(A0)
            if len(snapshot) not in (0, 4) or len({m.payload for m in snapshot}) > 1:
                bad.append(snapshot)

    assert run_threads([writer] + [reader] * 4) == []
    assert bad == []