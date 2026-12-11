r"""Checks, on the REAL CC4 simulator, that defenders can talk without changing any score.

For each seed it plays the 10 rules twice: once silently, once with every defender wrapped in a
SharingPolicy and messaging=True (messages go through our MessageBus). The scores and the action
counts must be identical, and the talking run must report 5 defenders x 499 steps = 2495 messages.

    cd D:\Coding\SC_Project\Sentinel
    D:\Coding\SC_Project\cage-challenge-4\venv\Scripts\python.exe scripts\check_messaging.py

The script finds CybORG in the cage-challenge-4 folder next to this repository. If yours is
elsewhere, set CYBORG_HOME to that folder first.

Note: the messages travel on our in-process MessageBus. They are not yet sent through the CC4
wrapper's own message block, so they cannot change what the simulator does.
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

from sentinel.comm.sharing_policy import SharingPolicy
from sentinel.dsl.policy_engine import PolicyEngine
from sentinel.dsl.policy_parser import PolicyParser
from sentinel.runner.cyborg_factory import make_wrapper
from sentinel.runner.episode_runner import EpisodeRunner
from sentinel.runner.scenario_config import ScenarioConfig

POLICY = PolicyParser().parse_file(ROOT / "policies" / "defender_rules.sentinel")
silent = lambda agent, catalog: PolicyEngine(POLICY, catalog)
talking = lambda agent, catalog: SharingPolicy(PolicyEngine(POLICY, catalog))

for seed in (1234, 1, 2):
    config = ScenarioConfig(seed=seed, steps=500)
    t0 = time.perf_counter()
    quiet = EpisodeRunner(make_wrapper(config), config, silent).run()
    chatty = EpisodeRunner(make_wrapper(config), config, talking, workers=4, timeout=30, messaging=True).run()
    same = (quiet.team_total, quiet.team_history, quiet.sent) == (chatty.team_total, chatty.team_history, chatty.sent)
    print(f"seed {seed}: silent {quiet.team_total} | talking {chatty.team_total} | "
          f"messages {chatty.messages} | identical score and actions: {same} ({time.perf_counter() - t0:.0f}s)",
          flush=True)
