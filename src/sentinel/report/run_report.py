"""A readable summary of one completed simulator episode (FR-23)."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass

from sentinel.report.audit_log import AuditEntry
from sentinel.runner.episode_runner import EpisodeResult


def _format_counts(counts: Mapping[str, int]) -> str:
    return ", ".join(f"{action}={count}" for action, count in sorted(counts.items())) or "none"


@dataclass(frozen=True)
class RunReport:
    """Summarises the score and defender actions of one run.

    Abstraction function:
        AF(result, entries) is the summary of the episode in result. The entries give
        the actions sent by each defender and identify replacements and busy decisions.

    Rep invariant:
      - result is an EpisodeResult.
      - entries is a tuple of AuditEntry values within the episode's step range.
      - The action, replacement and skip totals in entries agree with result.

    Representation exposure: none. The result and the tuple of entries are immutable.
    """

    result: EpisodeResult
    entries: tuple[AuditEntry, ...]

    def __post_init__(self) -> None:
        """Validates an episode result and its audit snapshot.

        Requires: entries, if valid, is the complete audit snapshot for result.
        Ensures: the report satisfies its rep invariant.
        Raises:
            ValueError: if the types, step range or totals violate the invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()

    def _rep_error(self) -> str | None:
        if not isinstance(self.result, EpisodeResult):
            return "result must be an EpisodeResult"
        if not isinstance(self.entries, tuple) or not all(
            isinstance(entry, AuditEntry) for entry in self.entries
        ):
            return "entries must be a tuple of AuditEntry values"
        if any(entry.step >= self.result.steps for entry in self.entries):
            return "entries must be within the episode's step range"
        actions = Counter(entry.sent_action.type.name for entry in self.entries)
        replaced = sum(entry.replaced for entry in self.entries)
        skipped = sum(entry.skipped for entry in self.entries)
        if (actions != dict(self.result.sent)
                or replaced != self.result.replaced or skipped != self.result.skipped):
            return "audit totals must match the episode result"
        return None

    def _check_rep(self) -> bool:
        problem = self._rep_error()
        assert problem is None, f"RunReport rep invariant broken: {problem}"
        return True

    def format(self) -> str:
        """Formats the team score, actual actions and decision counts.

        Requires: nothing.
        Ensures: defenders and action types appear in name order. Replacement
        and busy decisions include the Sleep action sent to the simulator.
        Returns:
            A plain text summary without a trailing newline.
        """
        assert self._check_rep()
        lines = [
            f"Seed: {self.result.seed}",
            f"Steps played: {self.result.steps}",
            f"Team score: {self.result.team_total}",
            f"Actions sent: {_format_counts(dict(self.result.sent))}",
            f"Invalid actions replaced: {self.result.replaced}",
            f"Busy decisions skipped: {self.result.skipped}",
            "",
            "Actions by defender",
        ]
        actions: dict[str, Counter[str]] = defaultdict(Counter)
        replaced: Counter[str] = Counter()
        skipped: Counter[str] = Counter()
        for entry in self.entries:
            actions[entry.agent][entry.sent_action.type.name] += 1
            replaced[entry.agent] += entry.replaced
            skipped[entry.agent] += entry.skipped
        for agent, counts in sorted(actions.items()):
            lines.append(
                f"  {agent}: {_format_counts(counts)} "
                f"(replaced={replaced[agent]}, skipped={skipped[agent]})"
            )
        if not actions:
            lines.append("  No defender decisions recorded.")
        assert self._check_rep()
        return "\n".join(lines)
