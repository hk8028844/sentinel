import pytest
from sentinel.model.finding import FileFinding
from sentinel.model.observation import Observation
from sentinel.runner.observation_builder import ObservationBuilder

H = "restricted_zone_a_subnet_user_host_3"
A = "blue_agent_0"
BITS = [[False] * 8 for _ in range(4)]


def finding(host=H, name="escalate.sh", step=3):
    return FileFinding(step=step, host=host, name=name, path="/tmp/", density=0.9)


def make(**overrides):
    fields = dict(step=3, agent=A, phase=0)
    fields.update(overrides)
    return Observation(**fields)


# ---- Observation ------------------------------------------------------------------------------

def test_findings_default_to_empty():
    assert make().findings == ()


@pytest.mark.parametrize("bad", [[finding()], (finding(), "x"), "findings"])
def test_rejects_bad_findings(bad):
    with pytest.raises(ValueError):
        make(findings=bad)


def test_findings_on_a_host_keeps_order():
    a, b, c = finding("h1", "a.sh"), finding("h2", "b.sh"), finding("h1", "c.sh")
    o = make(findings=(a, b, c))
    assert o.findings_on("h1") == (a, c)
    assert o.findings_on("nobody") == ()


# ---- ObservationBuilder, using the dictionary the real Analyse returned ----------------------

def analyse_result(files):
    return {
        "success": "TRUE",
        "action": f"Analyse {H}",
        "message": BITS,
        H: {"Files": files},
    }


REAL_FILE = {"Density": 0.9, "File Name": "escalate.sh", "Known File": "UNKNOWN", "Known Path": "TEMP", "Path": "/tmp/"}


def test_analyse_result_becomes_a_finding_and_no_event():
    o = ObservationBuilder().build(analyse_result([REAL_FILE]), A, 51)
    assert o.events == ()
    assert o.findings == (FileFinding(step=51, host=H, name="escalate.sh", path="/tmp/", density=0.9),)
    assert o.last_action == f"Analyse {H}" and not o.busy


def test_several_files_keep_their_order():
    second = dict(REAL_FILE, **{"File Name": "cmd.sh", "Density": 0.7})
    o = ObservationBuilder().build(analyse_result([REAL_FILE, second]), A, 51)
    assert [f.name for f in o.findings] == ["escalate.sh", "cmd.sh"]


def test_analyse_that_finds_nothing_has_no_findings():
    raw = {"success": "TRUE", "action": f"Analyse {H}", "message": BITS}
    assert ObservationBuilder().build(raw, A, 13).findings == ()


def test_empty_files_list_has_no_findings():
    assert ObservationBuilder().build(analyse_result([]), A, 51).findings == ()


def test_the_reset_view_has_no_findings():
    assert ObservationBuilder().build(analyse_result([REAL_FILE]), A, 0).findings == ()


def test_file_entry_without_a_name_is_skipped():
    o = ObservationBuilder().build(analyse_result([{"Density": 0.9, "Path": "/tmp/"}]), A, 51)
    assert o.findings == ()


def test_alerts_and_findings_can_arrive_together():
    raw = analyse_result([REAL_FILE])
    raw["other_host"] = {
        "Interface": [{"ip_address": "10.0.0.5"}],
        "Processes": [{"Connections": [{"local_address": "10.0.0.5", "local_port": 80}]}],
        "System info": {"Hostname": "other_host"},
    }
    o = ObservationBuilder().build(raw, A, 51)
    assert o.alert_hosts() == ("other_host",)
    assert [f.host for f in o.findings] == [H]