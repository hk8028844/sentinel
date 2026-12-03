import pytest
from dataclasses import FrozenInstanceError
from sentinel.model.observation import Observation
from sentinel.model.security_event import SecurityEvent

BITS = (False,) * 8


def ev(host="h1", step=3):
    return SecurityEvent(step=step, host=host, local_ip="10.0.0.1", local_port=22)


def make(**overrides):
    fields = dict(step=3, agent="blue_agent_0", phase=0)
    fields.update(overrides)
    return Observation(**fields)


def test_defaults_are_empty_and_idle():
    o = make()
    assert o.success == "UNKNOWN" and o.last_action is None
    assert o.events == () and o.messages == () and not o.busy


def test_is_immutable():
    with pytest.raises(FrozenInstanceError):
        make().step = 4


@pytest.mark.parametrize("success,busy", [("IN_PROGRESS", True), ("TRUE", False), ("FALSE", False), ("UNKNOWN", False)])
def test_busy_only_while_in_progress(success, busy):
    assert make(success=success).busy is busy


@pytest.mark.parametrize("step", [-1, 1.5, "3", True])
def test_rejects_bad_step(step):
    with pytest.raises(ValueError):
        make(step=step)


@pytest.mark.parametrize("agent", ["", None, 5])
def test_rejects_bad_agent(agent):
    with pytest.raises(ValueError):
        make(agent=agent)


@pytest.mark.parametrize("phase", [-1, 3, "0", None, True, 0.0, 1.0, 2.0])
def test_rejects_bad_phase(phase):
    with pytest.raises(ValueError):
        make(phase=phase)


@pytest.mark.parametrize("phase", [0, 1, 2])
def test_accepts_the_three_phases(phase):
    assert make(phase=phase).phase == phase


@pytest.mark.parametrize("success", ["", "MAYBE", None, "true"])
def test_rejects_bad_success(success):
    with pytest.raises(ValueError):
        make(success=success)


@pytest.mark.parametrize("last", ["", 5])
def test_rejects_bad_last_action(last):
    with pytest.raises(ValueError):
        make(last_action=last)


@pytest.mark.parametrize("events", [[ev()], (ev(), "x"), "events"])
def test_rejects_bad_events(events):
    with pytest.raises(ValueError):
        make(events=events)


@pytest.mark.parametrize("messages", [[BITS], (BITS[:7],), ((1,) * 8,), (BITS, [False] * 8), "x"])
def test_rejects_bad_messages(messages):
    with pytest.raises(ValueError):
        make(messages=messages)


def test_accepts_four_messages():
    assert len(make(messages=(BITS,) * 4).messages) == 4


def test_events_on_a_host_keeps_order():
    a, b, c = ev("h1"), ev("h2"), ev("h1", step=4)
    o = make(events=(a, b, c))
    assert o.events_on("h1") == (a, c)
    assert o.events_on("h2") == (b,)
    assert o.events_on("nobody") == ()


def test_alert_hosts_in_first_report_order_without_repeats():
    o = make(events=(ev("h2"), ev("h1"), ev("h2"), ev("h3")))
    assert o.alert_hosts() == ("h2", "h1", "h3")
    assert make().alert_hosts() == ()
