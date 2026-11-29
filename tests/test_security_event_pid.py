import pytest
from sentinel.model.security_event import SecurityEvent


def make(**overrides):
    fields = dict(step=1, host="admin_network_subnet_user_host_0", local_ip="10.0.90.2")
    fields.update(overrides)
    return SecurityEvent(**fields)


def test_pid_defaults_to_none():
    assert make().pid is None


@pytest.mark.parametrize("pid", [0, 9583])
def test_accepts_a_non_negative_pid(pid):
    assert make(pid=pid).pid == pid


@pytest.mark.parametrize("bad", [-1, "12", 1.5, True])
def test_rejects_a_bad_pid(bad):
    with pytest.raises(ValueError):
        make(pid=bad)