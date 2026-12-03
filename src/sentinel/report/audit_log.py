"""Immutable defender decision records and a thread-safe in-memory audit log."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from typing import Optional

from sentinel.model.action import Action, ActionType

_LOCK_TYPE = type(Lock())


@dataclass(frozen=True)
class AuditEntry:
    """One defender decision, including any replacement with Sleep (FR-22).

    Requires: nothing about constructor arguments; they are validated.
    Ensures: a valid entry is immutable and distinguishes requested and sent actions.

    Abstraction function:
        AF(step, agent, action, reason, replaced, skipped) is the decision for `agent`
        at `step`. `action` is the policy's request, or Sleep when the defender is
        busy. `sent_action` is what was sent. `reason` is a short explanation supplied
        by the caller, not an inferred explanation or a record of hidden reasoning.

    Rep invariant:
      - step is an integer >= 0, excluding bool.
      - agent and reason are strings containing non-whitespace text.
      - action is an Action satisfying its own rep invariant.
      - replaced and skipped are bools, and are not both True.
      - A skipped decision has action == Action(SLEEP).

    Representation exposure: none. This frozen dataclass contains immutable strings,
    an integer, bools, and an immutable Action.
    """

    step: int
    agent: str
    action: Action
    reason: str
    replaced: bool = False
    skipped: bool = False

    def _rep_error(self) -> Optional[str]:
        """Returns the first broken invariant clause, or None."""
        if isinstance(self.step, bool) or not isinstance(self.step, int) or self.step < 0:
            return "step must be an integer >= 0"
        if not isinstance(self.agent, str) or not self.agent.strip():
            return "agent must contain non-whitespace text"
        if not isinstance(self.reason, str) or not self.reason.strip():
            return "reason must contain non-whitespace text"
        if not isinstance(self.action, Action) or self.action._rep_error() is not None:
            return "action must be a valid Action"
        if not isinstance(self.replaced, bool) or not isinstance(self.skipped, bool):
            return "replaced and skipped must be bools"
        if self.replaced and self.skipped:
            return "a decision cannot be both replaced and skipped"
        if self.skipped and self.action.type is not ActionType.SLEEP:
            return "a skipped decision must request Sleep"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant and returns True for use inside assert."""
        problem = self._rep_error()
        assert problem is None, f"AuditEntry rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Validates a newly created entry.

        Requires: nothing about the arguments.
        Ensures: the entry satisfies its rep invariant.

        Raises:
            ValueError: if any argument violates the invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()

    @property
    def sent_action(self) -> Action:
        """The action actually sent, including the Sleep fallback.

        Requires: nothing.
        Ensures: returns Sleep for a replaced request, otherwise returns action;
        the original requested action remains unchanged.

        Returns:
            The immutable action sent for this decision.
        """
        assert self._check_rep()
        result = Action(ActionType.SLEEP) if self.replaced else self.action
        assert self._check_rep()
        return result


class AuditLog:
    """An append-only, thread-safe sequence of defender decisions.

    Requires: nothing.
    Ensures: a newly constructed log is empty and satisfies its rep invariant.

    Abstraction function:
        AF(_entries) is the sequence of decisions in recording order. Repeated entries
        are retained. Concurrent writers are ordered by lock acquisition. For repeatable
        logs, the runner must record collected decisions in a fixed defender order.

    Rep invariant:
      - _entries is a list containing only valid AuditEntry objects.
      - _lock is a threading lock protecting every read and write of _entries.
      Cost: record() checks the structure and the newest entry (constant time) so that
      recording a whole episode stays linear; entries() re-checks every entry.

    Representation exposure: none. Storage starts as a fresh private list. record()
    accepts immutable entries and entries() returns a tuple snapshot. The private list
    and lock are never returned. Entries contain no wall-clock timestamps, so equal
    sequences of decisions give equal snapshots.
    """

    def __init__(self) -> None:
        """Creates an empty log with its own lock.

        Requires: nothing.
        Ensures: entries() is empty and this log shares no storage with another log.
        """
        self._entries: list[AuditEntry] = []
        self._lock = Lock()
        with self._lock:
            assert self._check_rep()

    def _check_rep(self, full: bool = False) -> bool:
        """Checks the invariant; callers hold _lock when the log may be shared.

        Entries are immutable and are validated when they are created and again when they
        are appended, so a quick check only needs the structure and the newest entry
        (constant time). full=True re-checks every stored entry (linear time).
        """
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        assert isinstance(self._entries, list), "entries must be stored in a list"
        checked = self._entries if full else self._entries[-1:]
        assert all(
            isinstance(item, AuditEntry) and item._check_rep() for item in checked
        ), "entries must contain only valid AuditEntry objects"
        return True

    def record(self, entry: AuditEntry) -> None:
        """Appends one decision without losing concurrent writers' records.

        Requires: entry is a valid AuditEntry.
        Ensures: entry is appended once, earlier entries are preserved, and the
        invariant holds. A rejected argument leaves the stored entries unchanged.

        Args:
            entry: The immutable defender decision to record.

        Raises:
            ValueError: if entry is not an AuditEntry.
        """
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        with self._lock:
            assert self._check_rep()
            if not isinstance(entry, AuditEntry):
                raise ValueError("entry must be an AuditEntry")
            assert entry._check_rep()
            self._entries.append(entry)
            assert self._check_rep()

    def entries(self) -> tuple[AuditEntry, ...]:
        """Returns an immutable snapshot in recording order.

        Requires: nothing.
        Ensures: the result contains all entries at the instant the snapshot is taken;
        later recording does not change the snapshot or its entries.

        Returns:
            A tuple of immutable AuditEntry objects.
        """
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        with self._lock:
            assert self._check_rep(full=True)
            result = tuple(self._entries)
            assert self._check_rep(full=True)
            return result