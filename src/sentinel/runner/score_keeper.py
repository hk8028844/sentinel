"""ScoreKeeper: adds up the per-step reward and reports each defender's total and the team total."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from numbers import Real

_TOLERANCE = 1e-9


def _reward_value(value: object, agent: object) -> float:
    """Checks one reward and returns it as a float (internal helper)."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"reward for {agent!r} must be a real number, got {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"reward for {agent!r} must be finite, got {value!r}")
    return number


class ScoreKeeper:
    """Adds up the reward that the environment returns at every step (FR-15).

    In CC4 every defender receives the same reward at every step: it is one team reward.
    The team total is therefore that single value added up, and it is never the sum of the
    five defenders' values (that would count the same penalty five times).

    Abstraction function:
        AF(_agents, _totals, _team, _history, _steps) is the score of a run of _steps
        steps for the defenders _agents. _history[i] is the team reward at step i + 1,
        _team is the team's total score, and _totals[a] is the total that defender a
        received. Because the reward is shared, every defender's total equals the team total.

    Rep invariant:
      - _agents is a non-empty tuple of distinct, non-empty strings.
      - _totals has exactly the keys in _agents, and every value is a finite float.
      - _history is a list of finite floats with len(_history) == _steps.
      - _team is within a tiny tolerance of the sum of _history.
      - Every value in _totals is within that tolerance of _team.

    Representation exposure: none. The constructor copies the names it is given. add()
    reads the caller's dictionary but never keeps or changes it. Methods return floats,
    ints or tuples; the internal dict and list are never returned.
    """

    def __init__(self, agents: Sequence[str]) -> None:
        """Creates a keeper with no steps and a zero score for each defender.

        Requires: agents is a non-empty list or tuple of distinct, non-empty strings
        (a bare string is not accepted).
        Ensures: every total is 0, steps() is 0, and the keeper does not share state with
        `agents`.

        Args:
            agents: The defenders' names, such as 'blue_agent_0' to 'blue_agent_4'.

        Raises:
            ValueError: if agents is not a list or tuple, is empty, has a repeated name, or
                has a name that is not a non-empty string.
        """
        if not isinstance(agents, (list, tuple)) or not agents:
            raise ValueError("agents must be a non-empty list or tuple of names")
        for name in agents:
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"every defender name must be a non-empty string, got {name!r}")
        if len(set(agents)) != len(agents):
            raise ValueError("defender names must be distinct")
        self._agents = tuple(agents)
        self._totals = {name: 0.0 for name in self._agents}
        self._team = 0.0
        self._history: list[float] = []
        self._steps = 0
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert isinstance(self._agents, tuple) and self._agents, "agents must be a non-empty tuple"
        assert all(isinstance(a, str) and a.strip() for a in self._agents), "bad defender name"
        assert len(set(self._agents)) == len(self._agents), "repeated defender name"
        assert set(self._totals) == set(self._agents), "totals and agents disagree"
        assert all(isinstance(v, float) and math.isfinite(v) for v in self._totals.values()), \
            "a total is not a finite float"
        assert isinstance(self._history, list), "history must be a list"
        assert len(self._history) == self._steps, "history length and step count disagree"
        assert all(isinstance(v, float) and math.isfinite(v) for v in self._history), \
            "a history value is not a finite float"
        assert math.isclose(self._team, math.fsum(self._history), rel_tol=_TOLERANCE,
                            abs_tol=_TOLERANCE), "team total is not the sum of the history"
        assert all(math.isclose(v, self._team, rel_tol=_TOLERANCE, abs_tol=_TOLERANCE)
                   for v in self._totals.values()), "a defender's total differs from the team total"
        return True

    def add(self, rewards: Mapping[str, float]) -> None:
        """Adds one step's rewards.

        Requires: rewards is a mapping with exactly one entry per defender in agents(), each a
        finite real number (not a bool), and all of them equal (the shared team reward,
        allowing a tiny float rounding difference).
        Ensures: steps() grows by 1, every defender's total and the team total grow by the
        shared value (the team total grows once, not five times), and the value is appended to
        team_history(). A rejected call changes nothing.

        Args:
            rewards: The reward of each defender for this step, as the environment returned it.

        Raises:
            ValueError: if rewards is not a mapping, misses or adds a defender, holds a value that
                is not a finite real number, or holds values that differ between defenders.
        """
        assert self._check_rep()
        if not isinstance(rewards, Mapping):
            raise ValueError("rewards must be a mapping from defender name to reward")
        if set(rewards) != set(self._agents):
            raise ValueError(f"rewards must be given for exactly {list(self._agents)}")
        values = {name: _reward_value(rewards[name], name) for name in self._agents}
        shared = values[self._agents[0]]
        for name, value in values.items():
            if not math.isclose(value, shared, rel_tol=_TOLERANCE, abs_tol=_TOLERANCE):
                raise ValueError(
                    f"{name!r} got {value} but {self._agents[0]!r} got {shared}: "
                    "the team reward is expected to be the same for every defender"
                )
        for name, value in values.items():
            self._totals[name] += value
        self._team += shared
        self._history.append(shared)
        self._steps += 1
        assert self._check_rep()

    def total(self, agent: str) -> float:
        """The total reward one defender has received so far.

        Requires: agent is one of the names in agents().
        Ensures: the result equals team_total() (within rounding), because the reward is shared.

        Args:
            agent: A defender's name.

        Returns:
            That defender's total reward.

        Raises:
            ValueError: if agent is not one of the defenders.
        """
        assert self._check_rep()
        if not isinstance(agent, str) or agent not in self._totals:
            raise ValueError(f"unknown defender {agent!r}")
        result = self._totals[agent]
        assert self._check_rep()
        return result

    def team_total(self) -> float:
        """The team's total reward so far: the shared reward added up once.

        Requires: nothing.
        Ensures: the result is the sum of team_history() and is not multiplied by the number of
        defenders; it is 0 before the first step.

        Returns:
            The team total.
        """
        assert self._check_rep()
        result = self._team
        assert self._check_rep()
        return result

    def steps(self) -> int:
        """How many steps have been added.

        Requires: nothing.
        Ensures: the result is >= 0 and equals len(team_history()).

        Returns:
            The number of successful add() calls.
        """
        assert self._check_rep()
        result = self._steps
        assert self._check_rep()
        return result

    def team_history(self) -> tuple[float, ...]:
        """The team reward of every step, oldest first.

        Requires: nothing.
        Ensures: the result is a new immutable tuple with one value per step; adding more steps
        later does not change a tuple already returned.

        Returns:
            The per-step team rewards.
        """
        assert self._check_rep()
        result = tuple(self._history)
        assert self._check_rep()
        return result

    def agents(self) -> tuple[str, ...]:
        """The defenders this keeper scores, in the order they were given.

        Requires: nothing.
        Ensures: the result is a non-empty tuple of distinct names.

        Returns:
            The defenders' names.
        """
        assert self._check_rep()
        result = self._agents
        assert self._check_rep()
        return result