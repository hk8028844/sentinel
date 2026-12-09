"""Exercises the command with the real parser and runner and a small fake simulator."""

import pytest

from sentinel import cli
from sentinel.runner.scenario_config import ScenarioConfig
from test_episode_runner import FakeSim, NAMES, SLEEP_INDEX


@pytest.fixture
def policy(tmp_path):
    path = tmp_path / "sleep policy.sentinel"
    path.write_text("rule rest: when not alert() do Sleep;", encoding="utf-8")
    return path


def test_command_runs_the_policy_with_requested_settings(monkeypatch, policy, capsys):
    simulator = FakeSim(length=2, busy={NAMES[0]: (1,)})

    def make_wrapper(config):
        assert config == ScenarioConfig(seed=0, steps=3)
        return simulator

    monkeypatch.setattr(cli, "make_wrapper", make_wrapper)
    assert cli.main(["--policy", str(policy), "--seed", "0", "--steps", "3", "--workers", "4"]) == 0
    output = capsys.readouterr().out
    assert "Steps played: 2" in output
    assert "Team score: -2.0" in output
    assert "Busy decisions skipped: 1" in output
    assert "blue_agent_0: SLEEP=2 (replaced=0, skipped=1)" in output
    assert simulator.received == [{name: SLEEP_INDEX for name in NAMES}] * 2


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ([], "--policy"),
        (["--policy", "unused.sentinel", "--seed", "-1"], "seed must"),
        (["--policy", "unused.sentinel", "--steps", "2"], "steps must"),
        (["--policy", "unused.sentinel", "--workers", "0"], "invalid choice"),
        (["--policy", "unused.sentinel", "--workers", "5"], "invalid choice"),
    ],
)
def test_command_rejects_invalid_arguments(args, expected, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(args)
    assert exc.value.code == 2
    assert expected in capsys.readouterr().err


@pytest.mark.parametrize("exists", [False, True])
def test_command_rejects_missing_or_broken_policy(tmp_path, exists, capsys):
    policy = tmp_path / "broken.sentinel"
    if exists:
        policy.write_text("rule broken:", encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        cli.main(["--policy", str(policy)])
    assert exc.value.code == 2
    error = capsys.readouterr().err
    assert "cannot load policy" in error and str(policy) in error


def test_command_explains_missing_simulator(monkeypatch, policy, capsys):
    def make_wrapper(config):
        assert config == ScenarioConfig()
        raise ModuleNotFoundError("No module named 'CybORG'", name="CybORG")

    monkeypatch.setattr(cli, "make_wrapper", make_wrapper)
    with pytest.raises(SystemExit) as exc:
        cli.main(["--policy", str(policy)])
    assert exc.value.code == 1
    assert "CybORG environment" in capsys.readouterr().err


def test_help_can_run_without_a_policy(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--help"])
    assert exc.value.code == 0
    assert "--policy" in capsys.readouterr().out
