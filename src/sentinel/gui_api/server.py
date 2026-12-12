"""Small local web server (standard library only) for the Sentinel GUI.

Static files come from gui/; /api/* talks to the real Sentinel classes. Only files in the
policies folder and the episodes folder can be read or written, and only by plain file name.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Optional

from sentinel.gui_api.jobs import JobManager

NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
MAX_BODY = 200_000


def cyborg_status() -> dict:
    try:
        ok = importlib.util.find_spec("CybORG") is not None
    except (ImportError, ValueError):
        ok = False
    return {"available": ok, "python": sys.version.split()[0]}


def episode_meta(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    return {"file": path.name, "policy": d.get("policy"), "seed": d.get("seed"),
            "steps": len(d.get("frames", [])), "team_total": d.get("team_total"),
            "format": d.get("format", 1), "mtime": path.stat().st_mtime}


def validate_text(text: str) -> dict:
    """Parses policy text with the real ANTLR-based PolicyParser (syntax + semantic issues)."""
    from sentinel.dsl.policy_parser import PolicyParser
    result = PolicyParser().parse_with_errors(text, "editor")
    rules = [{"name": r.name} for r in (result.policy.rules if result.policy else ())]
    return {"ok": result.ok, "rules": len(rules),
            "issues": [{"kind": i.kind, "line": i.line, "column": i.column, "message": i.message}
                       for i in result.issues]}


def make_handler(root: Path, jobs: JobManager, policies: Path, episodes: Path):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=str(root), **k)

        def log_message(self, fmt, *args):  # quiet
            pass

        def end_headers(self):
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def _json(self, obj: Any, status: int = 200) -> None:
            body = json.dumps(obj).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                raise ValueError("request too large")
            data = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(data, dict):
                raise ValueError("JSON object expected")
            return data

        def do_GET(self):
            p = self.path.split("?")[0]
            if not p.startswith("/api/"):
                return super().do_GET()
            try:
                if p == "/api/status":
                    return self._json({"cyborg": cyborg_status(), "job": jobs.snapshot()})
                if p == "/api/job":
                    return self._json(jobs.snapshot())
                if p == "/api/policies":
                    return self._json([{"file": f.name, "text": f.read_text(encoding="utf-8")}
                                       for f in sorted(policies.glob("*.sentinel"))])
                if p == "/api/episodes":
                    out = []
                    for f in sorted(episodes.glob("*.json")):
                        if f.name != "latest.json":
                            try:
                                out.append(episode_meta(f))
                            except (ValueError, OSError):
                                pass
                    return self._json(out)
                m = re.fullmatch(r"/api/episodes/([^/]+)", p)
                if m and NAME.match(m.group(1)) and (episodes / m.group(1)).is_file():
                    return self._json(json.loads((episodes / m.group(1)).read_text(encoding="utf-8")))
                self._json({"error": "not found"}, 404)
            except Exception as exc:  # noqa: BLE001
                self._json({"error": str(exc)}, 500)

        def do_POST(self):
            try:
                data = self._body()
                if self.path == "/api/validate":
                    if not isinstance(data.get("text"), str):
                        raise ValueError("text must be a string")
                    return self._json(validate_text(data["text"]))
                if self.path == "/api/runs":
                    snap = jobs.start(str(data.get("policy", "")), data.get("seed"), data.get("steps"),
                                      data.get("workers"), bool(data.get("baseline")))
                    return self._json(snap, 202)
                self._json({"error": "not found"}, 404)
            except RuntimeError as exc:
                self._json({"error": str(exc)}, 409)
            except (ValueError, TypeError) as exc:
                self._json({"error": str(exc)}, 400)
            except Exception as exc:  # noqa: BLE001
                self._json({"error": f"{type(exc).__name__}: {exc}"}, 500)

    return Handler


def serve(root: Path, host: str = "127.0.0.1", port: int = 8000, make_env: Optional[Callable] = None):
    policies, episodes = root.parent / "policies", root / "episodes"
    episodes.mkdir(parents=True, exist_ok=True)
    jobs = JobManager(episodes, policies, make_env)
    return ThreadingHTTPServer((host, port), make_handler(root, jobs, policies, episodes))
