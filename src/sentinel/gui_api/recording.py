"""Plays one episode through the real EpisodeRunner and returns it as a JSON-ready dict.

The red/green session positions come from the simulator's internal state (a GOD VIEW the
defenders never see). Format 2 adds per-decision replaced/skipped flags to every blue entry;
format 1 files (no flags) are still read by the viewer, which derives them from `reason`.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, Optional

from sentinel.report.audit_log import AuditLog
from sentinel.runner.episode_runner import EpisodeRunner
from sentinel.runner.defender import SleepPolicy
from sentinel.runner.scenario_config import ScenarioConfig

FORMAT = 2
Progress = Callable[[int, float, float], None]  # step, team total so far, last reward


def subnet_of(host: str) -> str:
    if "_subnet" in host:
        return host.split("_subnet")[0]
    return "internet" if "internet" in host else host


class Recorder:
    """Forwards every call to the CC4 wrapper; after each step notes red/green sessions."""

    def __init__(self, env: Any, progress: Optional[Progress] = None) -> None:
        self.env, self.frames, self.rewards, self._progress = env, [], [], progress

    def __getattr__(self, name: str) -> Any:
        return getattr(self.env, name)

    def reset(self, *a, **k):
        out = self.env.reset(*a, **k)
        self.frames = [self.sessions()]
        return out

    def step(self, *a, **k):
        out = self.env.step(*a, **k)
        self.frames.append(self.sessions())
        self.rewards.append(float(next(iter(out[1].values()))))
        if self._progress:
            self._progress(len(self.rewards), sum(self.rewards), self.rewards[-1])
        return out

    def state(self):
        obj = self.env
        for _ in range(5):
            if hasattr(obj, "environment_controller"):
                return obj.environment_controller.state
            obj = getattr(obj, "env", None)
            if obj is None:
                break
        return None

    def sessions(self) -> dict:
        state, seen = self.state(), {"red": set(), "green": set()}
        if state is not None:
            for agent, sessions in getattr(state, "sessions", {}).items():
                kind = "red" if "red" in agent else "green" if "green" in agent else None
                for s in (sessions.values() if kind else ()):
                    if getattr(s, "hostname", None):
                        seen[kind].add(s.hostname)
        return {k: sorted(v) for k, v in seen.items()}


def record_episode(make_env: Callable, policy_factory: Callable, policy_name: str, seed: int,
                   steps: int, workers: int = 1, progress: Optional[Progress] = None) -> dict:
    """Runs one episode with the real EpisodeRunner and returns the episode dict."""
    config = ScenarioConfig(seed=seed, steps=steps)  # validates seed and steps
    env, audit = Recorder(make_env(config), progress), AuditLog()
    result = EpisodeRunner(env, config, policy_factory, audit, workers=workers).run()
    state = env.state()
    hosts = sorted(getattr(state, "hosts", {}) or {})
    if not hosts:
        hosts = sorted({w for i in range(5) for label in env.action_labels(f"blue_agent_{i}")
                        for w in label.split() if "_host_" in w})
    blue: dict[int, list] = {}
    for e in audit.entries():
        blue.setdefault(e.step, []).append({
            "agent": e.agent, "action": e.action.type.name, "target": e.action.target,
            "reason": e.reason, "replaced": e.replaced, "skipped": e.skipped})
    total, frames = 0.0, []
    for t, reward in enumerate(env.rewards):
        total += reward
        frames.append({"t": t, "reward": reward, "total": total, "blue": blue.get(t, []),
                       **env.frames[t + 1]})
    return {"format": FORMAT, "policy": policy_name, "seed": seed, "steps": steps, "workers": workers,
            "team_total": result.team_total, "replaced": result.replaced, "skipped": result.skipped,
            "sent": dict(result.sent), "hosts": [{"name": h, "subnet": subnet_of(h)} for h in hosts],
            "frames": frames, "state_available": state is not None}


def sleep_factory(_agent, _catalog):
    return SleepPolicy()


def policy_factory_from_file(path: Path) -> Callable:
    from sentinel.dsl.policy_engine import PolicyEngine
    from sentinel.dsl.policy_parser import PolicyParser
    policy = PolicyParser().parse_file(path)
    return lambda _agent, catalog: PolicyEngine(policy, catalog)
