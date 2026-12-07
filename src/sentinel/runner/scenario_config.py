"""ScenarioConfig: the settings that decide which CC4 episode is played."""

from __future__ import annotations

from dataclasses import dataclass


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class ScenarioConfig:
    """The seed and the episode length of one CC4 scenario (FR-01).

    The same seed gives the same episode, so a result can be repeated and compared.

    Abstraction function:
        AF(seed, steps) is the scenario that CybORG builds with random seed `seed` and an
        episode length of `steps` (CC4 evaluates 500). CybORG runs steps - 1 environment
        steps and then reports that the episode is over; last_step() is that number.

    Rep invariant:
      - seed is an integer (not a bool) >= 0.
      - steps is an integer (not a bool) >= 3, so that the three mission phases fit.

    Representation exposure: none. The frozen dataclass holds only two integers.
    """

    seed: int = 1234
    steps: int = 500

    def __post_init__(self) -> None:
        """Validates a new configuration.

        Requires: nothing about the arguments.
        Ensures: the configuration satisfies its rep invariant.

        Raises:
            ValueError: if seed is not an integer >= 0 or steps is not an integer >= 3.
        """
        if not _is_int(self.seed) or self.seed < 0:
            raise ValueError("seed must be an integer >= 0")
        if not _is_int(self.steps) or self.steps < 3:
            raise ValueError("steps must be an integer >= 3")

    def last_step(self) -> int:
        """The number of environment steps in a full episode.

        Requires: nothing.
        Ensures: the result is steps - 1, the last step number whose observation the
        ObservationBuilder accepts (it rejects step numbers >= steps).

        Returns:
            The step number at which a full episode ends.
        """
        return self.steps - 1