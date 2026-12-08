"""Evaluation: plays policies over several seeds and summarises their team scores (FR-15, FR-16, FR-23)."""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Optional

from sentinel.runner.episode_runner import EpisodeResult, EpisodeRunner, PolicyFactory
from sentinel.runner.scenario_config import ScenarioConfig

_TOLERANCE = 1e-9

EnvFactory = Callable[[ScenarioConfig], Any]
Progress = Callable[[str, int, EpisodeResult], None]


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return isinstance(value, float) and math.isfinite(value)


def _close(a: float, b: float) -> bool:
    return math.isclose(a, b, rel_tol=_TOLERANCE, abs_tol=_TOLERANCE)


def _check_seeds(seeds: object) -> tuple[int, ...]:
    """Checks a seed list and returns it as a tuple (internal helper)."""
    if not isinstance(seeds, (list, tuple)) or not seeds:
        raise ValueError("seeds must be a non-empty list or tuple")
    if not all(_is_int(s) and s >= 0 for s in seeds):
        raise ValueError("every seed must be an integer >= 0")
    if len(set(seeds)) != len(seeds):
        raise ValueError("seeds must be distinct")
    return tuple(seeds)


@dataclass(frozen=True)
class PolicySummary:
    """How one policy scored over several seeds (FR-16).

    Abstraction function:
        AF(name, seeds, totals, ...) is the result of playing the policy called `name` once
        for each seed in `seeds`. totals[i] is the team total for seeds[i]. mean, stdev, best
        and worst describe those totals (stdev is the sample standard deviation, and 0.0 for
        a single seed). mean_replaced and mean_skipped are the average number of replaced and
        skipped decisions per episode. mean_sent is the average number of times each action
        type was sent per episode, over all defenders.

    Rep invariant:
      - name is a non-empty string.
      - seeds is a non-empty tuple of distinct integers >= 0 (not bools).
      - totals is a tuple of finite floats with len(totals) == len(seeds).
      - mean, stdev, best and worst agree with totals (within rounding), and stdev >= 0.
      - mean_replaced and mean_skipped are finite floats >= 0.
      - mean_sent is a tuple of (name, value) pairs, sorted by name, with distinct names and
        finite float values > 0.

    Representation exposure: none. All fields are immutable (strings, numbers and tuples).
    """

    name: str
    seeds: tuple[int, ...]
    totals: tuple[float, ...]
    mean: float
    stdev: float
    best: float
    worst: float
    mean_replaced: float
    mean_skipped: float
    mean_sent: tuple[tuple[str, float], ...]

    def __post_init__(self) -> None:
        """Validates a new summary.

        Requires: nothing about the arguments.
        Ensures: the summary satisfies its rep invariant.

        Raises:
            ValueError: if any field breaks the rep invariant.
        """
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        if not isinstance(self.seeds, tuple):
            raise ValueError("seeds must be a tuple")
        _check_seeds(self.seeds)
        if not isinstance(self.totals, tuple) or len(self.totals) != len(self.seeds):
            raise ValueError("totals must be a tuple with one value per seed")
        if not all(_is_number(v) for v in self.totals):
            raise ValueError("totals must be finite floats")
        scalars = (self.mean, self.stdev, self.best, self.worst, self.mean_replaced, self.mean_skipped)
        if not all(_is_number(v) for v in scalars):
            raise ValueError("mean, stdev, best, worst, mean_replaced and mean_skipped must be finite floats")
        n = len(self.totals)
        expected_stdev = statistics.stdev(self.totals) if n > 1 else 0.0
        if not _close(self.mean, math.fsum(self.totals) / n):
            raise ValueError("mean must be the average of totals")
        if self.stdev < 0 or not _close(self.stdev, expected_stdev):
            raise ValueError("stdev must be the sample standard deviation of totals")
        if self.best != max(self.totals) or self.worst != min(self.totals):
            raise ValueError("best and worst must be the largest and smallest total")
        if self.mean_replaced < 0 or self.mean_skipped < 0:
            raise ValueError("mean_replaced and mean_skipped must be >= 0")
        if not isinstance(self.mean_sent, tuple) or not all(
            isinstance(p, tuple) and len(p) == 2 and isinstance(p[0], str) and _is_number(p[1]) and p[1] > 0
            for p in self.mean_sent
        ):
            raise ValueError("mean_sent must be a tuple of (name, value) pairs with values > 0")
        names = [p[0] for p in self.mean_sent]
        if names != sorted(set(names)):
            raise ValueError("mean_sent must be sorted by name, without repeated names")


def summarise(name: str, results: Sequence[EpisodeResult]) -> PolicySummary:
    """Summarises the episodes of one policy, one per seed.

    Requires: name is a non-empty string; results is a non-empty list or tuple of
    EpisodeResult with distinct seeds.
    Ensures: the summary's seeds and totals follow the order of results, and mean and stdev
    are computed from the team totals.

    Args:
        name: The policy's name, such as 'rules'.
        results: One EpisodeResult for each seed.

    Returns:
        The summary of those episodes.

    Raises:
        ValueError: if name is empty, results is empty or holds something else than
            EpisodeResult, or two results share a seed.
    """
    if not isinstance(results, (list, tuple)) or not results:
        raise ValueError("results must be a non-empty list or tuple")
    if not all(isinstance(r, EpisodeResult) for r in results):
        raise ValueError("every result must be an EpisodeResult")
    seeds = _check_seeds([r.seed for r in results])
    totals = tuple(r.team_total for r in results)
    n = len(results)
    sent: Counter[str] = Counter()
    for r in results:
        for action_name, count in r.sent:
            sent[action_name] += count
    return PolicySummary(
        name=name,
        seeds=seeds,
        totals=totals,
        mean=math.fsum(totals) / n,
        stdev=statistics.stdev(totals) if n > 1 else 0.0,
        best=max(totals),
        worst=min(totals),
        mean_replaced=sum(r.replaced for r in results) / n,
        mean_skipped=sum(r.skipped for r in results) / n,
        mean_sent=tuple((k, v / n) for k, v in sorted(sent.items())),
    )


@dataclass(frozen=True)
class EvaluationReport:
    """The summaries of several policies played on the same seeds (FR-23).

    Abstraction function:
        AF(summaries) is a comparison of the policies named in `summaries`. Every policy was
        played on the same seeds, so their totals can be compared seed by seed.

    Rep invariant:
      - summaries is a non-empty tuple of PolicySummary with distinct names.
      - Every summary has the same seeds, in the same order.

    Representation exposure: none. The tuple and its PolicySummary items are immutable.
    """

    summaries: tuple[PolicySummary, ...]

    def __post_init__(self) -> None:
        """Validates a new report.

        Requires: nothing about the arguments.
        Ensures: the report satisfies its rep invariant.

        Raises:
            ValueError: if summaries is empty, holds something else than PolicySummary, repeats
                a name, or mixes different seeds.
        """
        if not isinstance(self.summaries, tuple) or not self.summaries:
            raise ValueError("summaries must be a non-empty tuple")
        if not all(isinstance(s, PolicySummary) for s in self.summaries):
            raise ValueError("every summary must be a PolicySummary")
        names = [s.name for s in self.summaries]
        if len(set(names)) != len(names):
            raise ValueError("policy names must be distinct")
        if any(s.seeds != self.summaries[0].seeds for s in self.summaries):
            raise ValueError("every policy must be played on the same seeds")

    def names(self) -> tuple[str, ...]:
        """The policy names, in the order they were played.

        Requires: nothing.
        Ensures: the result has one distinct name per summary.

        Returns:
            The names.
        """
        return tuple(s.name for s in self.summaries)

    def summary(self, name: str) -> PolicySummary:
        """The summary of one policy.

        Requires: name is one of names().
        Ensures: the result is the summary with that name.

        Args:
            name: A policy name.

        Returns:
            Its summary.

        Raises:
            ValueError: if no policy has that name.
        """
        for s in self.summaries:
            if s.name == name:
                return s
        raise ValueError(f"unknown policy {name!r}")

    def gain(self, name: str, baseline: str) -> float:
        """How much better a policy scored than a baseline, on average.

        Requires: name and baseline are in names().
        Ensures: the result is mean(name) - mean(baseline); it is positive when the policy
        scored higher (rewards are penalties, so higher means fewer penalties).

        Args:
            name: The policy to judge.
            baseline: The policy to compare against, usually 'sleep'.

        Returns:
            The difference of the mean team totals.

        Raises:
            ValueError: if either name is unknown.
        """
        return self.summary(name).mean - self.summary(baseline).mean

    def wins(self, name: str, baseline: str) -> int:
        """On how many seeds a policy scored strictly higher than a baseline.

        Requires: name and baseline are in names().
        Ensures: the result is between 0 and the number of seeds.

        Args:
            name: The policy to judge.
            baseline: The policy to compare against.

        Returns:
            The number of seeds where the policy's total was higher.

        Raises:
            ValueError: if either name is unknown.
        """
        a, b = self.summary(name), self.summary(baseline)
        return sum(1 for x, y in zip(a.totals, b.totals) if x > y)

    def format_table(self, baseline: Optional[str] = None) -> str:
        """The score table as text, one row per policy.

        Requires: baseline is None or one of names().
        Ensures: the text lists the seeds, then one row per policy with mean, standard
        deviation, best, worst, replaced and skipped; if a baseline is given, each other
        policy also shows its gain over it and on how many seeds it won.

        Args:
            baseline: The policy to compare against, or None for no comparison columns.

        Returns:
            A multi-line string ready to print.

        Raises:
            ValueError: if baseline is not None and not a policy name.
        """
        if baseline is not None:
            self.summary(baseline)
        seeds = self.summaries[0].seeds
        width = max(len("policy"), *(len(s.name) for s in self.summaries))
        header = f"{'policy':<{width}}  {'mean':>10}  {'std dev':>9}  {'best':>10}  {'worst':>10}  {'replaced':>8}  {'skipped':>7}"
        if baseline is not None:
            header += f"  {'gain':>10}  {'wins':>6}"
        lines = [f"Team total over {len(seeds)} seeds: {', '.join(str(s) for s in seeds)}", header]
        for s in self.summaries:
            row = (f"{s.name:<{width}}  {s.mean:>10.1f}  {s.stdev:>9.1f}  {s.best:>10.1f}  {s.worst:>10.1f}"
                   f"  {s.mean_replaced:>8.1f}  {s.mean_skipped:>7.1f}")
            if baseline is not None:
                if s.name == baseline:
                    row += f"  {'-':>10}  {'-':>6}"
                else:
                    row += f"  {self.gain(s.name, baseline):>+10.1f}  {self.wins(s.name, baseline):>3}/{len(seeds)}"
            lines.append(row)
        return "\n".join(lines)

    def format_actions(self) -> str:
        """The average number of actions sent per episode, one line per policy.

        Requires: nothing.
        Ensures: each line names a policy and lists its action types with their average
        counts per episode (over all defenders), sorted by action name.

        Returns:
            A multi-line string ready to print.
        """
        lines = ["Average actions sent per episode (all defenders):"]
        for s in self.summaries:
            counts = ", ".join(f"{k} {v:.1f}" for k, v in s.mean_sent)
            lines.append(f"  {s.name}: {counts}")
        return "\n".join(lines)


class Evaluator:
    """Plays several policies on the same seeds and builds an EvaluationReport (FR-16).

    For each policy and each seed it makes a new simulator with make_env(config), plays one
    episode with an EpisodeRunner, and keeps the EpisodeResult. Nothing is shared between
    episodes, so the order of policies and seeds does not change any score.

    Abstraction function:
        AF(_make_env, _policies, _seeds, _steps, _progress) is an experiment: every policy in
        _policies is played once for each seed in _seeds, with episodes of _steps steps, on
        simulators built by _make_env. _progress, if given, is told about each finished episode.

    Rep invariant:
      - _make_env is callable.
      - _policies is a non-empty dict from distinct non-empty names to callable policy factories.
      - _seeds is a non-empty tuple of distinct integers >= 0.
      - _steps is an integer >= 3.
      - _progress is None or callable.

    Representation exposure: none of the fields is returned. The constructor copies the
    policies and seeds it is given. Reports are immutable.
    """

    def __init__(
        self,
        make_env: EnvFactory,
        policies: Mapping[str, PolicyFactory],
        seeds: Sequence[int],
        steps: int = 500,
        progress: Optional[Progress] = None,
    ) -> None:
        """Creates an evaluator. Nothing is played yet.

        Requires: make_env is callable as make_env(config) and returns a CC4 wrapper (or a
        fake with reset, step and action_labels); policies is a non-empty mapping from
        distinct non-empty names to policy factories (callable as factory(agent, catalog));
        seeds is a non-empty list or tuple of distinct integers >= 0; steps is an integer >= 3;
        progress is None or callable as progress(policy_name, seed, result).
        Ensures: no simulator has been made and nothing has been played.

        Args:
            make_env: Builds a fresh simulator for one ScenarioConfig.
            policies: The policies to compare, by name. Their order is kept.
            seeds: The random seeds to play each policy on.
            steps: The episode length passed to every ScenarioConfig.
            progress: Called after every episode, or None.

        Raises:
            ValueError: if any argument breaks the requirements above.
        """
        if not callable(make_env):
            raise ValueError("make_env must be callable")
        if not isinstance(policies, Mapping) or not policies:
            raise ValueError("policies must be a non-empty mapping")
        for name, factory in policies.items():
            if not isinstance(name, str) or not name.strip():
                raise ValueError("every policy name must be a non-empty string")
            if not callable(factory):
                raise ValueError(f"the factory for policy {name!r} must be callable")
        checked_seeds = _check_seeds(seeds)
        if not _is_int(steps) or steps < 3:
            raise ValueError("steps must be an integer >= 3")
        if progress is not None and not callable(progress):
            raise ValueError("progress must be None or callable")
        self._make_env = make_env
        self._policies = dict(policies)
        self._seeds = checked_seeds
        self._steps = steps
        self._progress = progress
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert callable(self._make_env), "make_env must be callable"
        assert isinstance(self._policies, dict) and self._policies, "policies must be a non-empty dict"
        assert all(isinstance(n, str) and n.strip() and callable(f) for n, f in self._policies.items()), \
            "bad policy entry"
        assert isinstance(self._seeds, tuple) and self._seeds, "seeds must be a non-empty tuple"
        assert all(_is_int(s) and s >= 0 for s in self._seeds), "bad seed"
        assert len(set(self._seeds)) == len(self._seeds), "repeated seed"
        assert _is_int(self._steps) and self._steps >= 3, "bad episode length"
        assert self._progress is None or callable(self._progress), "progress must be None or callable"
        return True

    def run(self) -> EvaluationReport:
        """Plays every policy on every seed and summarises the results.

        Requires: the simulators and the policies keep their contracts (see EpisodeRunner.run).
        Ensures: each policy was played exactly once per seed, in the order given, on a new
        simulator each time; the report holds one summary per policy, in the order given, all on
        the same seeds. progress, if given, was called once per episode in that order.

        Returns:
            The report comparing all policies.

        Raises:
            ValueError: if a simulator or a policy breaks its contract during an episode.
        """
        assert self._check_rep()
        summaries = []
        for name, factory in self._policies.items():
            results = []
            for seed in self._seeds:
                config = ScenarioConfig(seed=seed, steps=self._steps)
                result = EpisodeRunner(self._make_env(config), config, factory).run()
                results.append(result)
                if self._progress is not None:
                    self._progress(name, seed, result)
            summaries.append(summarise(name, results))
        report = EvaluationReport(tuple(summaries))
        assert self._check_rep()
        return report