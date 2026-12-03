import enum
from ipaddress import IPv4Address, IPv4Network

import pytest

from sentinel.model.security_event import SecurityEvent
from sentinel.runner.observation_builder import ObservationBuilder


class Ternary(enum.Enum):
    """Stand-in for CybORG's TernaryEnum, so these tests need no simulator."""
    TRUE = 1
    UNKNOWN = 2
    IN_PROGRESS = 4
    FALSE = 3


A = "blue_agent_0"
QUIET = [[False] * 8 for _ in range(4)]
IP = IPv4Address


def sysinfo(name):
    return {"Hostname": name}


def alert_host(name, ip, processes):
    return {"Interface": [{"ip_address": IP(ip)}], "Processes": processes, "System info": sysinfo(name)}


def conn(local, lport=None, remote=None, rport=None):
    c = {"local_address": IP(local)}
    if lport is not None:
        c["local_port"] = lport
    if remote is not None:
        c["remote_address"] = IP(remote)
    if rport is not None:
        c["remote_port"] = rport
    return {"Connections": [c]}


def raw_with(hosts=None, success=Ternary.UNKNOWN, action="Sleep", message=QUIET):
    raw = dict(hosts or {})
    if action is not None:
        raw["action"] = action
    if success is not None:
        raw["success"] = success
    if message is not None:
        raw["message"] = message
    return raw


@pytest.fixture
def builder():
    return ObservationBuilder()


# ---- the shapes of raw dictionary we saw in the simulator -------------------------------------

def test_reset_view_lists_hosts_but_creates_no_events(builder):
    reset = {
        "success": Ternary.UNKNOWN,
        "restricted_zone_a_subnet_router": {
            "Interface": [{"Subnet": IPv4Network("10.0.26.0/24"), "interface_name": "eth0", "ip_address": IP("10.0.26.209")}],
            "Processes": [{"PID": 8, "username": "ubuntu"}],
            "Sessions": [{"PID": 8, "agent": A, "session_id": 1}],
            "System info": sysinfo("restricted_zone_a_subnet_router"),
        },
    }
    o = builder.build(reset, A, 0)
    assert o.events == () and o.messages == () and o.last_action is None
    assert o.step == 0 and o.phase == 0 and not o.busy


def test_quiet_step_has_no_events_and_four_messages(builder):
    o = builder.build(raw_with(), A, 5)
    assert o.events == () and o.last_action == "Sleep" and o.success == "UNKNOWN"
    assert o.messages == tuple(tuple([False] * 8) for _ in range(4))


def test_single_connection_alert(builder):
    hosts = {"admin_network_subnet_user_host_3": alert_host("admin_network_subnet_user_host_3", "10.0.90.221",
                                                            [conn("10.0.90.221", lport=53258)])}
    o = builder.build(raw_with(hosts), "blue_agent_4", 1)
    assert o.events == (SecurityEvent(step=1, host="admin_network_subnet_user_host_3",
                                      local_ip="10.0.90.221", local_port=53258),)


def test_probe_alert_one_event_per_connection_in_order(builder):
    procs = [conn("10.0.27.189", 22, "10.0.27.53", 58064), conn("10.0.27.189", 1, "10.0.27.53", 56363),
             conn("10.0.27.189", 25, "10.0.27.53", 55365), conn("10.0.27.189", 3390, "10.0.27.53", 54612)]
    hosts = {"operational_zone_a_subnet_user_host_4": alert_host("operational_zone_a_subnet_user_host_4", "10.0.27.189", procs)}
    o = builder.build(raw_with(hosts), "blue_agent_1", 13)
    assert [e.local_port for e in o.events] == [22, 1, 25, 3390]
    assert {e.remote_ip for e in o.events} == {"10.0.27.53"}
    assert [e.remote_port for e in o.events] == [58064, 56363, 55365, 54612]
    assert all(e.step == 13 and e.host == "operational_zone_a_subnet_user_host_4" for e in o.events)


def test_connection_without_a_local_port(builder):
    hosts = {"restricted_zone_a_subnet_server_host_2": alert_host(
        "restricted_zone_a_subnet_server_host_2", "10.0.90.196", [conn("10.0.90.196", remote="10.0.26.252", rport=54723)])}
    (e,) = builder.build(raw_with(hosts), A, 24).events
    assert e.local_port is None and e.remote_ip == "10.0.26.252" and e.remote_port == 54723


def test_flood_of_connections_plus_a_pid_entry(builder):
    procs = [conn("10.0.90.2", remote="10.0.90.196", rport=22)]
    procs += [conn("10.0.90.2", 22, "10.0.90.196", 56967) for _ in range(10)]
    procs += [{"PID": 9583}]
    hosts = {"admin_network_subnet_user_host_0": alert_host("admin_network_subnet_user_host_0", "10.0.90.2", procs)}
    o = builder.build(raw_with(hosts, action=None), "blue_agent_4", 27)
    assert len(o.events) == 12                       # 11 connection entries and the PID entry
    assert o.events[-1].pid == 9583 and o.events[-1].local_port is None and o.events[-1].remote_ip is None
    assert sum(e.local_port == 22 for e in o.events) == 10


def test_several_hosts_with_the_same_ip_stay_separate_by_name(builder):
    entry = lambda name: alert_host(name, "10.0.90.2", [conn("10.0.90.2", remote="10.0.90.196", rport=22)])
    hosts = {n: entry(n) for n in ("admin_network_subnet_router", "admin_network_subnet_user_host_0", "admin_network_subnet_user_host_5")}
    o = builder.build(raw_with(hosts), "blue_agent_4", 27)
    assert o.alert_hosts() == tuple(hosts)
    assert {e.local_ip for e in o.events} == {"10.0.90.2"}


def test_a_connection_that_pairs_with_a_pid(builder):
    procs = [{"PID": 77, "Connections": [{"local_address": IP("10.0.0.5"), "local_port": 80}]}]
    hosts = {"h": alert_host("h", "10.0.0.5", procs)}
    (e,) = builder.build(raw_with(hosts), A, 2).events
    assert e.pid == 77 and e.local_port == 80


# ---- busy defenders ---------------------------------------------------------------------------

def test_busy_defender_has_in_progress_and_no_action(builder):
    o = builder.build(raw_with(success=Ternary.IN_PROGRESS, action=None), A, 2)
    assert o.busy and o.last_action is None


def test_finished_action_is_reported_with_its_label(builder):
    o = builder.build(raw_with(success=Ternary.TRUE, action="Analyse restricted_zone_a_subnet_server_host_0"), A, 3)
    assert not o.busy and o.last_action == "Analyse restricted_zone_a_subnet_server_host_0"


@pytest.mark.parametrize("value,name", [("TRUE", "TRUE"), ("in_progress", "IN_PROGRESS"), (None, "UNKNOWN"), (Ternary.FALSE, "FALSE")])
def test_success_accepts_enums_and_strings(builder, value, name):
    assert builder.build(raw_with(success=value), A, 1).success == name


def test_missing_success_means_unknown(builder):
    assert builder.build(raw_with(success=None), A, 1).success == "UNKNOWN"


def test_rejects_an_unknown_success_value(builder):
    with pytest.raises(ValueError):
        builder.build(raw_with(success="MAYBE"), A, 1)


# ---- mission phase ----------------------------------------------------------------------------

@pytest.mark.parametrize("step,phase", [(0, 0), (166, 0), (167, 1), (333, 1), (334, 2), (499, 2)])
def test_phase_comes_from_the_step(builder, step, phase):
    assert builder.build(raw_with(), A, step).phase == phase


def test_phase_uses_the_builders_episode_length():
    assert ObservationBuilder(total_steps=100).build(raw_with(), A, 34).phase == 1


# ---- messages ---------------------------------------------------------------------------------

def test_message_bits_are_converted_to_bools(builder):
    bits = [[1, 0, 0, 0, 0, 0, 0, 1], [0] * 8, [0] * 8, [0] * 8]
    o = builder.build(raw_with(message=bits), A, 1)
    assert o.messages[0] == (True, False, False, False, False, False, False, True)


def test_missing_message_key_gives_no_messages(builder):
    assert builder.build(raw_with(message=None), A, 1).messages == ()


def test_rejects_a_message_that_is_not_eight_bits(builder):
    with pytest.raises(ValueError):
        builder.build(raw_with(message=[[False] * 7]), A, 1)


@pytest.mark.parametrize("bit", [-1, 2, "0", 1.0, None])
def test_rejects_nonbinary_message_values(builder, bit):
    with pytest.raises(ValueError, match="message bits"):
        builder.build(raw_with(message=[[bit] + [0] * 7]), A, 1)


def test_accepts_array_like_message_rows(builder):
    class MessageRow:
        def tolist(self):
            return [True] + [False] * 7

    assert builder.build(raw_with(message=[MessageRow()]), A, 1).messages == (
        (True,) + (False,) * 7,
    )


# ---- skipping what we cannot use --------------------------------------------------------------

def test_host_entry_without_an_ip_is_skipped(builder):
    hosts = {"h": {"Processes": [conn("10.0.0.5", 80)], "System info": sysinfo("h")}}
    assert builder.build(raw_with(hosts), A, 2).events == ()


def test_process_with_neither_connections_nor_pid_is_skipped(builder):
    hosts = {"h": alert_host("h", "10.0.0.5", [{"username": "ubuntu"}])}
    assert builder.build(raw_with(hosts), A, 2).events == ()


def test_non_mapping_host_entries_are_skipped(builder):
    assert builder.build(raw_with({"odd": 5}), A, 2).events == ()


# ---- bad input --------------------------------------------------------------------------------

@pytest.mark.parametrize("raw", [None, [], "raw", 5])
def test_rejects_a_raw_observation_that_is_not_a_mapping(builder, raw):
    with pytest.raises(ValueError):
        builder.build(raw, A, 1)


@pytest.mark.parametrize("step", [-1, 500, 1.5, "1"])
def test_rejects_a_step_outside_the_episode(builder, step):
    with pytest.raises(ValueError):
        builder.build(raw_with(), A, step)


@pytest.mark.parametrize("agent", ["", None])
def test_rejects_a_bad_agent(builder, agent):
    with pytest.raises(ValueError):
        builder.build(raw_with(), agent, 1)


@pytest.mark.parametrize("total", [0, 2, -1, "500"])
def test_rejects_a_bad_episode_length(total):
    with pytest.raises(ValueError):
        ObservationBuilder(total_steps=total)


def test_builds_the_same_observation_twice(builder):
    hosts = {"h": alert_host("h", "10.0.0.5", [conn("10.0.0.5", 80)])}
    raw = raw_with(hosts)
    assert builder.build(raw, A, 4) == builder.build(raw, A, 4)
