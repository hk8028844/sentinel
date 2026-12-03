"""Observation: everything one defender knows at one step, as immutable values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sentinel.model.finding import FileFinding
from sentinel.model.message import MESSAGE_BITS
from sentinel.model.security_event import SecurityEvent

SUCCESS_VALUES = ("TRUE", "FALSE", "UNKNOWN", "IN_PROGRESS")


@dataclass(frozen=True)
class Observation:
    """An immutable view of the world for one defender at one step.

    Abstraction function:
        AF(step, agent, phase, success, last_action, events, findings, messages) is what
        defender `agent` knows after `step` environment steps: the phase its next action
        will run under, the outcome of its last action, the alerts and Analyse findings
        just reported, and the four 8-bit messages from the other defenders.

    Rep invariant:
      - step >= 0 (not a bool), agent is a non-empty string, phase is an int in 0..2.
      - success is one of TRUE, FALSE, UNKNOWN, IN_PROGRESS.
      - last_action is None or a non-empty string (the label of the action that
        just finished, such as 'Analyse host_0').
      - events is a tuple of SecurityEvent, in the order they were reported.
      - findings is a tuple of FileFinding, in the order they were reported.
      - messages is a tuple of tuples of exactly 8 bools (one 8-bit message each).

    Representation exposure: none. Collections must already be tuples (a list is
    rejected, not copied), and tuples of immutable values cannot be changed through the
    reference a caller keeps. Getters return tuples built from the stored ones.

    A defender is busy exactly while its action is still running, which CybORG reports
    as success == IN_PROGRESS. Actions sent while busy are dropped.
    """

    step: int
    agent: str
    phase: int
    success: str = "UNKNOWN"
    last_action: Optional[str] = None
    events: tuple[SecurityEvent, ...] = ()
    messages: tuple[tuple[bool, ...], ...] = ()
    findings: tuple[FileFinding, ...] = ()

    def _rep_error(self) -> Optional[str]:
        """The first broken rep-invariant clause as text, or None if the rep is sound."""
        if isinstance(self.step, bool) or not isinstance(self.step, int) or self.step < 0:
            return "step must be an integer >= 0"
        if not isinstance(self.agent, str) or not self.agent:
            return "agent must be a non-empty string"
        if not isinstance(self.phase, int) or isinstance(self.phase, bool) or self.phase not in (0, 1, 2):
            return "phase must be an integer from 0 to 2"
        if self.success not in SUCCESS_VALUES:
            return f"success must be one of {SUCCESS_VALUES}"
        if self.last_action is not None and (
            not isinstance(self.last_action, str) or not self.last_action
        ):
            return "last_action must be None or a non-empty string"
        if not isinstance(self.events, tuple) or not all(
            isinstance(e, SecurityEvent) for e in self.events
        ):
            return "events must be a tuple of SecurityEvent"
        if not isinstance(self.findings, tuple) or not all(
            isinstance(f, FileFinding) for f in self.findings
        ):
            return "findings must be a tuple of FileFinding"
        if not isinstance(self.messages, tuple) or not all(
            isinstance(m, tuple) and len(m) == MESSAGE_BITS and all(isinstance(b, bool) for b in m)
            for m in self.messages
        ):
            return "messages must be a tuple of tuples of 8 bools"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        problem = self._rep_error()
        assert problem is None, f"Observation rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Rejects an Observation that breaks the rep invariant.

        Requires: nothing about the arguments (they are checked here).
        Ensures: the new Observation satisfies the rep invariant.

        Raises:
            ValueError: if any field breaks the rep invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()

    @property
    def busy(self) -> bool:
        """True while the defender's last action is still running.

        Requires: nothing.
        Ensures: the result is True exactly when success == 'IN_PROGRESS'; this
        Observation is not changed.

        Returns:
            Whether the defender is busy.
        """
        assert self._check_rep()
        result = self.success == "IN_PROGRESS"
        assert self._check_rep()
        return result

    def events_on(self, host: str) -> tuple[SecurityEvent, ...]:
        """The events reported on one host, in order.

        Requires: nothing about host (an unknown host just has no events).
        Ensures: the result holds exactly the events whose host equals `host`, in the
        order of self.events; this Observation is not changed.

        Args:
            host: The host name to look for.

        Returns:
            A new tuple of that host's events (empty if none).
        """
        assert self._check_rep()
        result = tuple(e for e in self.events if e.host == host)
        assert self._check_rep()
        return result

    def findings_on(self, host: str) -> tuple[FileFinding, ...]:
        """The files an Analyse found on one host, in order.

        Requires: nothing about host (an unknown host just has no findings).
        Ensures: the result holds exactly the findings whose host equals `host`, in the
        order of self.findings; this Observation is not changed.

        Args:
            host: The host name to look for.

        Returns:
            A new tuple of that host's findings (empty if none).
        """
        assert self._check_rep()
        result = tuple(f for f in self.findings if f.host == host)
        assert self._check_rep()
        return result

    def alert_hosts(self) -> tuple[str, ...]:
        """Names of hosts with at least one event, in order of first report, no repeats.

        Requires: nothing.
        Ensures: the result has no repeats and holds exactly the hosts that appear in
        self.events, ordered by their first event; this Observation is not changed.

        Returns:
            A new tuple of host names (empty if there are no events).
        """
        assert self._check_rep()
        seen: dict[str, None] = {}
        for e in self.events:
            seen.setdefault(e.host)
        result = tuple(seen)
        assert self._check_rep()
        return result
