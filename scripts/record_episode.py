r"""Records one episode on the REAL CC4 simulator for the GUI (same code the GUI's Start button uses).

    D:\Coding\SC_Project\cage-challenge-4\venv\Scripts\python.exe scripts\record_episode.py --seed 1234
Writes gui/episodes/<policy>-seed<seed>.json and latest.json. Red/green positions are the simulator's
internal state (god view); the defenders never see them.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
CC4 = Path(os.environ.get("CYBORG_HOME", ROOT.parent / "cage-challenge-4"))
if (CC4 / "CybORG").is_dir():
    sys.path.insert(0, str(CC4))

from sentinel.gui_api.recording import policy_factory_from_file, record_episode, sleep_factory  # noqa: E402
from sentinel.runner.cyborg_factory import make_wrapper  # noqa: E402


def main():
    p = argparse.ArgumentParser(description="Record one episode for the GUI.")
    p.add_argument("--seed", type=int, default=1234)
    p.add_argument("--steps", type=int, default=500)
    p.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    p.add_argument("--policy", choices=["rules", "sleep"], default="rules")
    a = p.parse_args()
    factory = sleep_factory if a.policy == "sleep" else policy_factory_from_file(ROOT / "policies" / "defender_rules.sentinel")
    data = record_episode(make_wrapper, factory, a.policy, a.seed, a.steps, a.workers)
    out = ROOT / "gui" / "episodes"
    out.mkdir(parents=True, exist_ok=True)
    for name in (f"{a.policy}-seed{a.seed}.json", "latest.json"):
        (out / name).write_text(json.dumps(data), encoding="utf-8")
    print(f"{a.policy} seed {a.seed}: team total {data['team_total']}, {len(data['frames'])} steps, {len(data['hosts'])} hosts, "
          f"red/green positions {'recorded' if data['state_available'] else 'NOT available'}")


if __name__ == "__main__":
    main()
