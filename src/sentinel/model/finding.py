"""FileFinding: one suspicious file that an Analyse action found on a host."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class FileFinding:
    """An immutable record of one file reported by a finished Analyse.

    Abstraction function:
        AF(step, host, name, path, density) is the file called `name` in directory `path`
        that an Analyse finishing at `step` reported on `host`. `density` is the value
        CybORG attaches to the file (0.0 to 1.0).

    Rep invariant:
      - step is an integer >= 0 (not a bool).
      - host and name are non-empty strings (hosts are identified by name).
      - path is a string.
      - density is a number from 0.0 to 1.0 (not a bool).

    Representation exposure: none. All fields are immutable and the dataclass is frozen,
    so no defensive copy is needed.

    The finding does not say whether the file is malicious. That is the policy's decision.
    """

    step: int
    host: str
    name: str
    path: str
    density: float

    def _rep_error(self) -> Optional[str]:
        """The first broken rep-invariant clause as text, or None if the rep is sound."""
        if not _is_int(self.step) or self.step < 0:
            return "step must be an integer >= 0"
        if not isinstance(self.host, str) or not self.host:
            return "host must be a non-empty string"
        if not isinstance(self.name, str) or not self.name:
            return "name must be a non-empty string"
        if not isinstance(self.path, str):
            return "path must be a string"
        if (
            isinstance(self.density, bool)
            or not isinstance(self.density, (int, float))
            or not 0.0 <= self.density <= 1.0
        ):
            return "density must be a number from 0.0 to 1.0"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        problem = self._rep_error()
        assert problem is None, f"FileFinding rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Rejects a finding that breaks the rep invariant.

        Requires: nothing about the arguments (they are checked here).
        Ensures: the new finding satisfies the rep invariant.

        Raises:
            ValueError: if any field breaks the rep invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()
