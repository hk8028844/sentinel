import pytest
from dataclasses import FrozenInstanceError
from sentinel.model.security_event import SecurityEvent


def make(**overrides):
    fields = dict(
        step=1,
        host="admin_network_subnet_user_host_0",
        local_ip="10.0.90.2",
        local_port=22,
        remote_ip="10.0.90.196",
        remote_port=54385,
    )
    fields.update(overrides)
    return SecurityEvent(**fields)


def test_valid_event_keeps_its_fields():
    e = make()
    assert e.host == "admin_network_subnet_user_host_0"
    assert e.local_port == 22
    assert e.remote_ip == "10.0.90.196"


def test_remote_side_and_port_are_optional():
    e = make(local_port=None, remote_ip=None, remote_port=None)
    assert e.remote_ip is None


def test_event_is_immutable():
    e = make()
    with pytest.raises(FrozenInstanceError):
        e.step = 2


@pytest.mark.parametrize("bad", ["", "10.0.90", "10.0.90.256", "10.0.90.002", "abc", "10.0.90.2.1"])
def test_rejects_bad_local_ip(bad):
    with pytest.raises(ValueError):
        make(local_ip=bad)


@pytest.mark.parametrize("bad", ["", "10.0.90.256", "10.0.90.002"])
def test_rejects_bad_remote_ip(bad):
    with pytest.raises(ValueError):
        make(remote_ip=bad)


@pytest.mark.parametrize("port", [0, 65535])
def test_accepts_port_boundaries(port):
    assert make(local_port=port).local_port == port


@pytest.mark.parametrize("port", [-1, 65536])
def test_rejects_ports_outside_range(port):
    with pytest.raises(ValueError):
        make(remote_port=port)


def test_step_boundary():
    assert make(step=0).step == 0
    with pytest.raises(ValueError):
        make(step=-1)


@pytest.mark.parametrize("host", ["", None])
def test_rejects_empty_host(host):
    with pytest.raises(ValueError):
        make(host=host)


def test_details_length_boundary():
    assert len(make(details="x" * 500).details) == 500
    with pytest.raises(ValueError):
        make(details="x" * 501)


@pytest.mark.parametrize("ip", ["0.0.0.0", "10.0.90.2", "255.255.255.255"])
def test_accepts_valid_ips(ip):
    assert make(local_ip=ip).local_ip == ip


@pytest.mark.parametrize("bad", [None, "-1.0.0.1", "1.2.3", "abc.def.ghi.jkl"])
def test_rejects_more_bad_local_ips(bad):
    with pytest.raises(ValueError):
        make(local_ip=bad)


def test_rejects_none_details():
    with pytest.raises(ValueError):
        make(details=None)


def test_default_details_is_empty():
    assert make().details == ""