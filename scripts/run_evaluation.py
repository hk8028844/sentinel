r"""Plays Sleep and the 10 rules on several seeds on the REAL CC4 simulator and prints the table.

Run it with the CybORG virtual environment (it needs CybORG, gym and the ANTLR runtime):

    cd D:\Coding\SC_Project\Sentinel
    D:\Coding\SC_Project\cage-challenge-4\venv\Scripts\python.exe scripts\run_evaluation.py

The script finds CybORG in the cage-challenge-4 folder next to this repository. If yours is
elsewhere, set CYBORG_HOME to that folder first.

It takes about 10 minutes for 10 seeds. Do not press Ctrl+C during the first import.
"""

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# CybORG is a folder inside the cage-challenge-4 repository, not an installed package. Python only
# finds it if that folder is on the path, so look next to this repository (or in CYBORG_HOME).
CC4 = Path(os.environ.get("CYBORG_HOME", ROOT.parent / "cage-challenge-4"))
if (CC4 / "CybORG").is_dir():
    sys.path.insert(0, str(CC4))

from sentinel.dsl.policy_engine import PolicyEngine
from sentinel.dsl.policy_parser import PolicyParser
from sentinel.report.evaluation import Evaluator
from sentinel.runner.cyborg_factory import make_wrapper
from sentinel.runner.defender import SleepPolicy

POLICY = PolicyParser().parse_file(ROOT / "policies" / "defender_rules.sentinel")
SEEDS = [1234, 1, 2, 3, 4, 5, 6, 7, 8, 9]

start = time.perf_counter()
report = Evaluator(
    make_wrapper,
    {
        "sleep": lambda agent, catalog: SleepPolicy(),
        "rules": lambda agent, catalog: PolicyEngine(POLICY, catalog),
    },
    seeds=SEEDS,
    progress=lambda name, seed, result: print(f"  {name} seed {seed}: {result.team_total}", flush=True),
).run()

print()
print(report.format_table("sleep"))
print()
print(report.format_actions())
print("seconds: %.0f" % (time.perf_counter() - start))
