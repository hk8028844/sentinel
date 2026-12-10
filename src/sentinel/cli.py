"""Runs one CybORG episode from the terminal."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from sentinel.dsl.policy_engine import PolicyEngine
from sentinel.dsl.policy_parser import PolicyParser
from sentinel.report.audit_log import AuditLog
from sentinel.report.run_report import RunReport
from sentinel.runner.cyborg_factory import make_wrapper
from sentinel.runner.episode_runner import EpisodeRunner
from sentinel.runner.scenario_config import ScenarioConfig


def main(argv: Sequence[str] | None = None) -> int:
    """Reads command-line settings, runs a simulation and prints the report.

    Requires: argv is None or a sequence of argument strings.
    Ensures: a successful run prints the report for one episode. Invalid arguments,
    unreadable policies and simulator setup errors produce a terminal error message.
    Args:
        argv: Arguments without the program name, or None to read from the shell.
    Returns:
        Zero after a successful run.
    Raises:
        SystemExit: with status 0 for help, 2 for invalid input, or 1 for a run failure.
    """
    defaults = ScenarioConfig()
    parser = argparse.ArgumentParser(
        prog="sentinel",
        description="Run a Sentinel policy in the CybORG simulator and print the result.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--policy", type=Path, required=True, default=argparse.SUPPRESS,
                        help="path to a Sentinel policy file")
    parser.add_argument("--seed", type=int, default=defaults.seed, help="scenario seed (0 or more)")
    parser.add_argument("--steps", type=int, default=defaults.steps, help="scenario length (3 or more)")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1,
                        help="maximum number of simultaneous defender decisions")
    args = parser.parse_args(argv)
    try:
        config = ScenarioConfig(seed=args.seed, steps=args.steps)
    except ValueError as exc:
        parser.error(str(exc))
    try:
        policy = PolicyParser().parse_file(args.policy)
    except (OSError, SyntaxError, ValueError) as exc:
        parser.error(f"cannot load policy {args.policy}: {exc}")

    audit = AuditLog()
    try:
        runner = EpisodeRunner(
            make_wrapper(config),
            config,
            lambda _agent, catalog: PolicyEngine(policy, catalog),
            audit=audit,
            workers=args.workers,
        )
        result = runner.run()
        report = RunReport(result, audit.entries())
    except ImportError as exc:
        parser.exit(1, f"sentinel: run this command in the CybORG environment ({exc})\n")
    except ValueError as exc:
        parser.exit(1, f"sentinel: could not run the episode: {exc}\n")
    print(report.format())
    return 0
