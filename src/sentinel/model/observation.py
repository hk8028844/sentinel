"""Observation: everything one defender knows at one step, as immutable values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from sentinel.model.finding import FileFinding
from sentinel.model.security_event import SecurityEvent

SUCCESS_VALUES = ("TRUE", "FALSE", "UNKNOWN", "IN_PROGRESS")
MESSAGE_BITS = 8


@dataclass(frozen=True)
class Observation:
    """An immutable view of the world for one defender at one step.

    Invariants (checked on creation):
      - step >= 0, agent is a non-empty string, phase is 0, 1 or 2.
      - success is one of TRUE, FALSE, UNKNOWN, IN_PROGRESS.
      - last_action is None or a non-empty string (the label of the action that
        just finished, such as 'Analyse host_0').
      - events is a tuple of SecurityEvent, in the order they were reported.
      - findings is a tuple of FileFinding, in the order they were reported.
      - messages is a tuple of tuples of exactly 8 bools (one 8-bit message each).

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

    def __post_init__(self) -> None:
        if isinstance(self.step, bool) or not isinstance(self.step, int) or self.step < 0:
            raise ValueError("step must be an integer >= 0")
        if not isinstance(self.agent, str) or not self.agent:
            raise ValueError("agent must be a non-empty string")
        if isinstance(self.phase, bool) or self.phase not in (0, 1, 2):
            raise ValueError("phase must be 0, 1 or 2")
        if self.success not in SUCCESS_VALUES:
            raise ValueError(f"success must be one of {SUCCESS_VALUES}")
        if self.last_action is not None and (not isinstance(self.last_action, str) or not self.last_action):
            raise ValueError("last_action must be None or a non-empty string")
        if not isinstance(self.events, tuple) or not all(isinstance(e, SecurityEvent) for e in self.events):
            raise ValueError("events must be a tuple of SecurityEvent")
        if not isinstance(self.findings, tuple) or not all(isinstance(f, FileFinding) for f in self.findings):
            raise ValueError("findings must be a tuple of FileFinding")
        if not isinstance(self.messages, tuple) or not all(
            isinstance(m, tuple) and len(m) == MESSAGE_BITS and all(isinstance(b, bool) for b in m)
            for m in self.messages
        ):
            raise ValueError("messages must be a tuple of tuples of 8 bools")

    @property
    def busy(self) -> bool:
        """True while the defender's last action is still running."""
        return self.success == "IN_PROGRESS"

    def events_on(self, host: str) -> tuple[SecurityEvent, ...]:
        """The events reported on one host, in order."""
        return tuple(e for e in self.events if e.host == host)

    def findings_on(self, host: str) -> tuple[FileFinding, ...]:
        """The files an Analyse found on one host, in order."""
        return tuple(f for f in self.findings if f.host == host)

    def alert_hosts(self) -> tuple[str, ...]:
        """Names of hosts with at least one event, in order of first report, no repeats."""
        seen: dict[str, None] = {}
        for e in self.events:
            seen.setdefault(e.host)
        return tuple(seen)