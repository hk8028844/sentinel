"""Immutable eight-bit messages exchanged by the five CC4 blue defenders."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

BLUE_AGENTS = tuple(f"blue_agent_{index}" for index in range(5))
MESSAGE_BITS = 8


@dataclass(frozen=True)
class Message:
    """A sender and its eight-bit payload (FR-14).

    Requires: nothing about constructor arguments; they are validated.
    Ensures: a valid message is immutable and preserves all eight payload bits.

    Abstraction function:
        AF(sender, payload) is a message from `sender` carrying exactly `payload`.
        Sender identity is separate metadata, not part of the eight transmitted bits.
        Policies define what the bits mean; an all-zero payload is still a message.

    Rep invariant:
      - sender is one of blue_agent_0 through blue_agent_4.
      - payload is a tuple of exactly MESSAGE_BITS bools.

    Representation exposure: none. The frozen dataclass stores a string and a tuple
    of immutable bools. Mutable payloads are rejected; the codec copies raw inputs.
    """

    sender: str
    payload: tuple[bool, ...]

    def _rep_error(self) -> Optional[str]:
        """Returns the first broken invariant clause, or None."""
        if not isinstance(self.sender, str) or self.sender not in BLUE_AGENTS:
            return "sender must be one of the five blue agents"
        if (
            not isinstance(self.payload, tuple)
            or len(self.payload) != MESSAGE_BITS
            or not all(isinstance(bit, bool) for bit in self.payload)
        ):
            return "payload must be a tuple of exactly eight bools"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant and returns True for use inside assert."""
        problem = self._rep_error()
        assert problem is None, f"Message rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Validates a newly created message.

        Requires: nothing about the arguments.
        Ensures: the message satisfies its rep invariant.

        Raises:
            ValueError: if the sender or payload violates the invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()
