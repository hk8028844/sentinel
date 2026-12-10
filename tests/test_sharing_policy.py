"""SharingPolicy: wraps a policy so that a defender also tells the others what it saw (FR-14).

The wrapper never changes the action its inner policy chooses. It adds two things:
compose() builds the eight-bit message to send, receive() stores what the others sent.

Message layout (documented in the class): bit 0 = "I saw an alert this step",
bit 1 = "an Analyse found a suspicious file", bits 2 to 7 are unused (False).

Partitions
----------
constructor : valid inner | inner without decide | None
decide      : returns exactly what the inner policy returns, asks it once
compose     : quiet | alert | finding | both | agent that is not a blue defender
receive     : none | several | not a tuple | item that is not a Message | replaces older ones
heard       : starts empty | after receive
alerts_heard: none | some | all five others
"""

import pytest

from sentinel.comm.sharing_policy import SharingPolicy
from sentinel.model.action import Action, ActionType
from sentinel.model.finding import FileFinding
from sentinel.model.message import BLUE_AGENTS, Message
from sentinel.model.observation import Observation
from sentinel.model.security_event import SecurityEvent
from sentinel.runner.defender import SleepPolicy

A0, A1, A2, A3, A4 = BLUE_AGENTS
H0 = "restricted_zone_a_subnet_server_host_0"
REMOVE = Action(ActionType.REMOVE, H0)


class Fixed:
    def __init__(self, action):
        self.action, self.calls = action, 0

    def decide(self, observation):
        self.calls += 1
        return self.action


def obs(agent=A0, events=False, findings=False, step=3):
    ev = (SecurityEvent(step=step, host=H0, local_ip="10.0.26.10", local_port=22),) if events else ()
    fi = (FileFinding(step=step, host=H0, name="escalate.sh", path="/tmp/", density=0.9),) if findings else ()
    return Observation(step=step, agent=agent, phase=0, events=ev, findings=fi)


def msg(sender, *ones):
    return Message(sender, tuple(i in ones for i in range(8)))


# ---- constructor ------------------------------------------------------------------------------

def test_accepts_any_object_with_decide():
    SharingPolicy(SleepPolicy())


@pytest.mark.parametrize("bad", [None, "policy", 5, object()])
def test_rejects_an_inner_policy_without_decide(bad):
    with pytest.raises(ValueError):
        SharingPolicy(bad)


# ---- decide -----------------------------------------------------------------------------------

def test_decide_returns_what_the_inner_policy_returns_and_asks_it_once():
    inner = Fixed(REMOVE)
    assert SharingPolicy(inner).decide(obs()) == REMOVE
    assert inner.calls == 1


# ---- compose ----------------------------------------------------------------------------------

@pytest.mark.parametrize("events,findings,ones", [
    (False, False, ()),
    (True, False, (0,)),
    (False, True, (1,)),
    (True, True, (0, 1)),
])
def test_compose_sets_the_bits_that_describe_the_observation(events, findings, ones):
    m = SharingPolicy(SleepPolicy()).compose(obs(A3, events, findings))
    assert m == msg(A3, *ones)


def test_compose_always_returns_a_message_even_when_all_bits_are_zero():
    assert SharingPolicy(SleepPolicy()).compose(obs()) is not None


def test_compose_uses_the_defenders_own_name_as_sender():
    p = SharingPolicy(SleepPolicy())
    assert [p.compose(obs(a)).sender for a in BLUE_AGENTS] == list(BLUE_AGENTS)


def test_compose_rejects_an_observation_for_a_non_blue_agent():
    with pytest.raises(ValueError):
        SharingPolicy(SleepPolicy()).compose(obs("red_agent_0"))


# ---- receive / heard --------------------------------------------------------------------------

def test_a_new_policy_has_heard_nothing():
    p = SharingPolicy(SleepPolicy())
    assert p.heard() == () and p.alerts_heard() == 0


def test_receive_stores_the_messages_in_order():
    p = SharingPolicy(SleepPolicy())
    inbox = (msg(A1, 0), msg(A2), msg(A4, 1))
    p.receive(inbox)
    assert p.heard() == inbox


def test_a_later_receive_replaces_the_earlier_one():
    p = SharingPolicy(SleepPolicy())
    p.receive((msg(A1, 0),))
    p.receive(())
    assert p.heard() == ()


def test_receive_accepts_an_empty_inbox():
    p = SharingPolicy(SleepPolicy())
    p.receive(())
    assert p.heard() == ()


@pytest.mark.parametrize("bad", [None, "hi", [msg(A1)], (msg(A1), "x"), (None,), 5])
def test_receive_rejects_anything_but_a_tuple_of_messages(bad):
    p = SharingPolicy(SleepPolicy())
    with pytest.raises(ValueError):
        p.receive(bad)
    assert p.heard() == ()                         # a rejected call changes nothing


def test_alerts_heard_counts_messages_with_bit_zero_set():
    p = SharingPolicy(SleepPolicy())
    p.receive((msg(A1, 0), msg(A2), msg(A3, 0, 1), msg(A4, 1)))
    assert p.alerts_heard() == 2


def test_alerts_heard_with_all_four_others_alerting():
    p = SharingPolicy(SleepPolicy())
    p.receive(tuple(msg(a, 0) for a in (A1, A2, A3, A4)))
    assert p.alerts_heard() == 4


# ---- exposure and rep -------------------------------------------------------------------------

def test_heard_returns_an_immutable_tuple_and_old_snapshots_do_not_change():
    p = SharingPolicy(SleepPolicy())
    p.receive((msg(A1, 0),))
    first = p.heard()
    assert isinstance(first, tuple)
    p.receive(())
    assert first == (msg(A1, 0),)


def test_the_policy_exposes_only_its_methods():
    public = {n for n in dir(SharingPolicy(SleepPolicy())) if not n.startswith("_")}
    assert public == {"decide", "compose", "receive", "heard", "alerts_heard"}


def test_a_sound_policy_passes_check_rep():
    p = SharingPolicy(SleepPolicy())
    p.receive((msg(A1, 0),))
    assert p._check_rep() is True


@pytest.mark.parametrize("call", [
    lambda p: p.decide(obs()),
    lambda p: p.compose(obs()),
    lambda p: p.receive(()),
    lambda p: p.heard(),
    lambda p: p.alerts_heard(),
])
@pytest.mark.parametrize("breaker", [
    lambda p: setattr(p, "_heard", [msg(A1)]),          # a list, not a tuple
    lambda p: setattr(p, "_heard", ("x",)),             # not a Message
    lambda p: setattr(p, "_inner", None),               # lost the inner policy
])
def test_every_public_method_notices_a_broken_rep(call, breaker):
    p = SharingPolicy(SleepPolicy())
    breaker(p)
    with pytest.raises(AssertionError):
        call(p)
