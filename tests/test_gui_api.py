"""GUI backend: recording, background job, HTTP API (no CybORG needed: a fake simulator is used).

Partitions
----------
record_episode : normal | bad seed/steps | progress callback | flags present
JobManager     : valid start | invalid seed/steps/workers/policy name | path tricks | busy
                 | CybORG missing (ImportError) | run error | baseline writes a second file
HTTP API       : status | policies | episodes list/load | bad names | validate good/bad/non-string
                 | start run bad input | unknown route
"""
import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from sentinel.gui_api import recording
from sentinel.gui_api.jobs import JobManager
from sentinel.gui_api.server import serve

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "policies" / "defender_rules.sentinel"
NAMES = [f"blue_agent_{i}" for i in range(5)]
H0 = "restricted_zone_a_subnet_server_host_0"
LABELS = [f"Analyse {H0}", f"DeployDecoy {H0}", f"Remove {H0}", f"Restore {H0}",
          "BlockTrafficZone restricted_zone_a_subnet (10.0.26.0/24) <- admin_network_subnet (10.0.90.0/24)",
          "AllowTrafficZone restricted_zone_a_subnet (10.0.26.0/24) <- admin_network_subnet (10.0.90.0/24)",
          "Monitor", "Sleep"]
BITS = [[False] * 8 for _ in range(4)]


class FakeSim:
    def __init__(self, length=6):
        self.length, self.t = length, 0

    def reset(self):
        self.t = 0
        return ({n: {"success": "UNKNOWN"} for n in NAMES}, {n: {} for n in NAMES})

    def action_labels(self, agent):
        return list(LABELS)

    def step(self, actions):
        self.t += 1
        over = self.t >= self.length
        raw = {n: {"action": "Sleep", "message": BITS, "success": "TRUE"} for n in NAMES}
        return (raw, {n: -2.0 for n in NAMES}, {n: False for n in NAMES}, {n: over for n in NAMES},
                {n: {} for n in NAMES})


def make_env(config):
    return FakeSim(config.steps - 1)


def wait_done(jobs, timeout=20):
    end = time.time() + timeout
    while jobs.snapshot()["state"] in ("starting", "running") and time.time() < end:
        time.sleep(0.02)
    return jobs.snapshot()


@pytest.fixture
def dirs(tmp_path):
    pol, eps = tmp_path / "policies", tmp_path / "episodes"
    pol.mkdir()
    eps.mkdir()
    (pol / "defender_rules.sentinel").write_text(POLICY.read_text(encoding="utf-8"), encoding="utf-8")
    return pol, eps


# ---- recording ---------------------------------------------------------------------------------

def test_record_episode_has_frames_totals_and_flags():
    seen = []
    d = recording.record_episode(make_env, recording.sleep_factory, "sleep", 7, 6, 1,
                                 lambda s, t, r: seen.append((s, t, r)))
    assert d["format"] == 2 and d["seed"] == 7 and d["policy"] == "sleep" and len(d["frames"]) == 5
    assert d["team_total"] == -10.0 and d["frames"][-1]["total"] == -10.0
    assert seen[0] == (1, -2.0, -2.0) and seen[-1][0] == 5
    entry = d["frames"][0]["blue"][0]
    assert set(entry) == {"agent", "action", "target", "reason", "replaced", "skipped"}
    assert d["state_available"] is False and d["hosts"][0]["subnet"] == "restricted_zone_a"
    json.dumps(d)


@pytest.mark.parametrize("seed,steps", [(-1, 10), (1, 2), (True, 10), ("1", 10)])
def test_record_episode_rejects_bad_config(seed, steps):
    with pytest.raises(ValueError):
        recording.record_episode(make_env, recording.sleep_factory, "sleep", seed, steps)


def test_threaded_recording_equals_serial():
    a = recording.record_episode(make_env, recording.sleep_factory, "sleep", 1, 8, 1)
    b = recording.record_episode(make_env, recording.sleep_factory, "sleep", 1, 8, 4)
    assert a["frames"] == b["frames"] and a["team_total"] == b["team_total"]


# ---- JobManager --------------------------------------------------------------------------------

def test_job_runs_saves_files_and_reports_progress(dirs):
    pol, eps = dirs
    jobs = JobManager(eps, pol, make_env)
    assert jobs.snapshot()["state"] == "idle"
    jobs.start("defender_rules.sentinel", 3, 6, 2, True)
    snap = wait_done(jobs)
    assert snap["state"] == "done", snap
    assert snap["files"] == ["defender_rules-seed3-n6.json", "sleep-seed3-n6.json"]
    assert snap["step"] == snap["total_steps"] == 10
    assert snap["scores"] == {"defender_rules": -10.0, "sleep": -10.0}
    assert (eps / "latest.json").exists()
    assert json.loads((eps / snap["files"][1]).read_text())["team_total"] == -10.0


@pytest.mark.parametrize("args", [
    ("defender_rules.sentinel", -1, 10, 1), ("defender_rules.sentinel", 1, 2, 1),
    ("defender_rules.sentinel", 1, 10, 0), ("defender_rules.sentinel", 1, 10, 5),
    ("defender_rules.sentinel", 1, 10, True), ("nope.sentinel", 1, 10, 1),
    ("../defender_rules.sentinel", 1, 10, 1), ("..\\defender_rules.sentinel", 1, 10, 1),
    ("/etc/passwd", 1, 10, 1), ("defender_rules.txt", 1, 10, 1), ("", 1, 10, 1)])
def test_job_rejects_bad_input_and_starts_nothing(dirs, args):
    pol, eps = dirs
    (pol / "defender_rules.txt").write_text("x")
    jobs = JobManager(eps, pol, make_env)
    with pytest.raises(ValueError):
        jobs.start(*args, False)
    assert jobs.snapshot()["state"] == "idle"


def test_second_start_while_running_is_refused(dirs):
    pol, eps = dirs
    gate = threading.Event()

    def slow_env(config):
        gate.wait(10)
        return make_env(config)

    jobs = JobManager(eps, pol, slow_env)
    jobs.start("defender_rules.sentinel", 1, 6, 1, False)
    with pytest.raises(RuntimeError):
        jobs.start("defender_rules.sentinel", 2, 6, 1, False)
    gate.set()
    assert wait_done(jobs)["state"] == "done"


def test_missing_cyborg_is_reported_not_raised(dirs):
    pol, eps = dirs

    def no_cyborg(config):
        raise ImportError("No module named 'CybORG'")

    jobs = JobManager(eps, pol, no_cyborg)
    jobs.start("defender_rules.sentinel", 1, 6, 1, False)
    snap = wait_done(jobs)
    assert snap["state"] == "error" and snap["kind"] == "cyborg_unavailable" and "CybORG" in snap["error"]


def test_a_failing_run_is_reported_and_a_new_run_is_possible(dirs):
    pol, eps = dirs
    jobs = JobManager(eps, pol, lambda c: (_ for _ in ()).throw(RuntimeError("boom")))
    jobs.start("defender_rules.sentinel", 1, 6, 1, False)
    assert wait_done(jobs)["kind"] == "run_failed"
    jobs._make_env = make_env
    jobs.start("defender_rules.sentinel", 1, 6, 1, False)
    assert wait_done(jobs)["state"] == "done"


# ---- HTTP API ----------------------------------------------------------------------------------

@pytest.fixture
def api(dirs, tmp_path):
    pol, eps = dirs
    root = tmp_path / "gui"
    root.mkdir()
    (root / "episodes").symlink_to(eps)
    (root / "index.html").write_text("<html>ok</html>")
    srv = serve(root, port=0, make_env=make_env)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def call(path, body=None):
        req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read() or b"null") if r.headers["Content-Type"] == "application/json" else r.read()
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    yield call, eps
    srv.shutdown()


def test_status_policies_and_static(api):
    call, _ = api
    s, body = call("/api/status")
    assert s == 200 and "available" in body["cyborg"] and body["job"]["state"] == "idle"
    s, pols = call("/api/policies")
    assert [p["file"] for p in pols] == ["defender_rules.sentinel"] and "rule decoy_first" in pols[0]["text"]
    assert call("/")[1] == b"<html>ok</html>"


def test_run_then_list_and_load_episode(api):
    call, eps = api
    s, _ = call("/api/runs", {"policy": "defender_rules.sentinel", "seed": 5, "steps": 6, "workers": 1})
    assert s == 202
    for _ in range(200):
        if call("/api/job")[1]["state"] == "done":
            break
        time.sleep(0.05)
    s, lst = call("/api/episodes")
    assert [e["file"] for e in lst] == ["defender_rules-seed5-n6.json"] and lst[0]["team_total"] == -10.0
    s, ep = call("/api/episodes/defender_rules-seed5-n6.json")
    assert s == 200 and len(ep["frames"]) == 5


@pytest.mark.parametrize("name", ["..%2Fx.json", "missing.json", "a%20b.json", "..", "x.txt"])
def test_episode_names_are_restricted(api, name):
    assert api[0]("/api/episodes/" + name)[0] == 404


def test_old_format_episode_is_listed(api):
    call, eps = api
    (eps / "old.json").write_text(json.dumps({"policy": "rules", "seed": 1, "team_total": -1.0, "hosts": [], "frames": []}))
    (eps / "broken.json").write_text("{not json")
    assert [e["file"] for e in call("/api/episodes")[1]] == ["old.json"]
    assert call("/api/episodes")[1][0]["format"] == 1


def test_validate_good_and_bad_policy(api):
    call, _ = api
    s, ok = call("/api/validate", {"text": POLICY.read_text(encoding="utf-8")})
    assert ok["ok"] is True and ok["issues"] == []
    s, bad = call("/api/validate", {"text": "rule x: when alert(host do Sleep;"})
    assert s == 200 and bad["ok"] is False and bad["issues"][0]["kind"] == "syntax" and bad["issues"][0]["line"] >= 1
    assert call("/api/validate", {"text": 5})[0] == 400


@pytest.mark.parametrize("body", [{}, {"policy": "../x", "seed": 1, "steps": 10, "workers": 1},
                                  {"policy": "defender_rules.sentinel", "seed": "a", "steps": 10, "workers": 1},
                                  {"policy": "defender_rules.sentinel", "seed": 1, "steps": 10, "workers": 9}])
def test_start_run_with_bad_input_is_400(api, body):
    assert api[0]("/api/runs", body)[0] == 400


def test_unknown_routes_are_404(api):
    assert api[0]("/api/nothing")[0] == 404 and api[0]("/api/nothing", {})[0] == 404
