"""Boundary tests: True and False are bools, not integers, so they must not pass as
a step, a port or a total. Python treats bool as a subclass of int, so every
"is this an int?" check has to exclude it explicitly."""

import pytest

from sentinel.model.mission_phase import mission_phase, phase_sizes
from sentinel.model.security_event import SecurityEvent


def event(**overrides):
    fields = dict(step=1, host="h", local_ip="10.0.0.1")
    fields.update(overrides)
    return SecurityEvent(**fields)


@pytest.mark.parametrize("field", ["step", "local_port", "remote_port"])
@pytest.mark.parametrize("bad", [True, False])
def test_security_event_rejects_a_bool_for_an_integer_field(field, bad):
    with pytest.raises(ValueError):
        event(**{field: bad})


@pytest.mark.parametrize("bad", [True, False])
def test_mission_phase_rejects_a_bool_step(bad):
    with pytest.raises(ValueError):
        mission_phase(bad)


@pytest.mark.parametrize("bad", [True, False])
def test_phase_functions_reject_a_bool_total(bad):
    with pytest.raises(ValueError):
        phase_sizes(bad)
    with pytest.raises(ValueError):
        mission_phase(0, total_steps=bad)


def test_real_integers_still_work_at_the_boundaries():
    assert event(step=0, local_port=0, remote_port=65535).step == 0
    assert mission_phase(0) == 0 and mission_phase(499) == 2
