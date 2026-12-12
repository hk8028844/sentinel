"""One background simulation at a time, with progress that the browser can poll.

A running CybORG episode cannot be interrupted safely (no cancel hook, threads cannot be
killed), so there is deliberately NO cancel. The job always runs to its end or its error.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

from sentinel.gui_api import recording


class JobManager:
    def __init__(self, episodes_dir: Path, policies_dir: Path, make_env: Optional[Callable] = None) -> None:
        self._dir, self._policies, self._make_env = episodes_dir, policies_dir, make_env
        self._lock = threading.Lock()
        self._job: dict[str, Any] = {"state": "idle"}

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._job)

    def _set(self, **kw) -> None:
        with self._lock:
            self._job.update(kw)

    def start(self, policy: str, seed: int, steps: int, workers: int, baseline: bool) -> dict:
        """Validates inputs and starts the job thread. Raises ValueError / RuntimeError."""
        from sentinel.runner.scenario_config import ScenarioConfig
        ScenarioConfig(seed=seed, steps=steps)
        if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 4:
            raise ValueError("workers must be an integer from 1 to 4")
        path = self._policies / policy
        if "/" in policy or "\\" in policy or path.suffix != ".sentinel" or not path.is_file():
            raise ValueError("policy must be the name of a .sentinel file in the policies folder")
        with self._lock:
            if self._job.get("state") in ("starting", "running"):
                raise RuntimeError("a simulation is already running")
            self._job = {"state": "starting", "policy": policy, "seed": seed, "steps": steps,
                         "workers": workers, "baseline": baseline, "phase": "loading simulator",
                         "step": 0, "total_steps": steps - 1, "team_total": 0.0, "last_reward": 0.0, "phase_name": "", "scores": {},
                         "files": [], "error": None, "started": time.time()}
        threading.Thread(target=self._run, args=(path, seed, steps, workers, baseline), daemon=True).start()
        return self.snapshot()

    def _env_factory(self) -> Callable:
        if self._make_env is not None:
            return self._make_env
        from sentinel.runner.cyborg_factory import make_wrapper  # needs CybORG
        return make_wrapper

    def _run(self, path: Path, seed: int, steps: int, workers: int, baseline: bool) -> None:
        try:
            make_env = self._env_factory()
            plans = [(path.stem, recording.policy_factory_from_file(path))]
            if baseline:
                plans.append(("sleep", recording.sleep_factory))
            self._set(state="running", total_steps=(steps - 1) * len(plans))
            files, scores = [], {}
            for i, (name, factory) in enumerate(plans):
                offset = i * (steps - 1)
                self._set(phase=f"{name} (episode {i + 1} of {len(plans)})", phase_name=name, team_total=0.0)
                data = recording.record_episode(
                    make_env, factory, name, seed, steps, workers,
                    lambda s, tot, last, o=offset: self._set(step=o + s, team_total=tot, last_reward=last))
                fname = f"{name}-seed{seed}-n{steps}.json"
                (self._dir / fname).write_text(json.dumps(data), encoding="utf-8")
                files.append(fname)
                scores[name] = data["team_total"]
                self._set(files=list(files), scores=dict(scores))
            (self._dir / "latest.json").write_text((self._dir / files[0]).read_text(encoding="utf-8"), encoding="utf-8")
            self._set(state="done", phase="completed", finished=time.time())
        except ImportError as exc:
            self._set(state="error", kind="cyborg_unavailable", error=f"CybORG could not be loaded: {exc}")
        except Exception as exc:  # noqa: BLE001 - reported to the browser, never crashes the server
            self._set(state="error", kind="run_failed", error=f"{type(exc).__name__}: {exc}")
