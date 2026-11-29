"""FileFinding: one suspicious file that an Analyse action found on a host."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FileFinding:
    """An immutable record of one file reported by a finished Analyse.

    Invariants (checked on creation):
      - step >= 0
      - host and name are non-empty strings (hosts are identified by name)
      - path is a string
      - density is a number from 0.0 to 1.0

    The finding does not say whether the file is malicious. That is the
    policy's decision.
    """

    step: int
    host: str
    name: str
    path: str
    density: float

    def __post_init__(self) -> None:
        if isinstance(self.step, bool) or not isinstance(self.step, int) or self.step < 0:
            raise ValueError("step must be an integer >= 0")
        if not isinstance(self.host, str) or not self.host:
            raise ValueError("host must be a non-empty string")
        if not isinstance(self.name, str) or not self.name:
            raise ValueError("name must be a non-empty string")
        if not isinstance(self.path, str):
            raise ValueError("path must be a string")
        if (
            isinstance(self.density, bool)
            or not isinstance(self.density, (int, float))
            or not 0.0 <= self.density <= 1.0
        ):
            raise ValueError("density must be a number from 0.0 to 1.0")