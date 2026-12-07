"""EnvAdapter: a checked view of the CC4 wrapper that the runner talks to."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sentinel.runner.scenario_config import ScenarioConfig


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class StepOutput:
    """What one environment step gives back.

    Abstraction function:
        AF(raw, rewards, done) is the result of one step: the raw observation of every
        defender, the reward of every defender, and whether the episode is over.

    Rep invariant:
      - raw and rewards are dicts with the same keys (the defenders' names).
      - done is a bool.

    Representation exposure: the dicts are new, but the raw observations inside `raw` are
    the simulator's own dictionaries and are passed on without copying. Callers must treat
    them as read-only; ObservationBuilder copies what it needs from them.
    """

    raw: dict[str, Any]
    rewards: dict[str, Any]
    done: bool


class EnvAdapter:
    """Talks to a CC4 wrapper (BlueFixedActionWrapper) and checks what comes back (FR-01).

    The wrapper must offer reset() -> (observations, info), step(actions) -> (observations,
    rewards, terminated, truncated, info) and action_labels(agent). Because the runner only
    sees this adapter, tests can use a small fake in place of the simulator.

    Abstraction function:
        AF(_env, _config, _agents, _steps, _done) is an episode in progress on `_env`:
        `_agents` are the defenders it reported at reset, `_steps` environment steps have
        been taken, and `_done` says the episode is over. Before the first reset() there
        is no episode: _agents is empty and _steps is 0.

    Rep invariant:
      - _config is a ScenarioConfig.
      - _agents is a tuple of distinct strings, in sorted order (empty before reset()).
      - 0 <= _steps <= _config.last_step().
      - _done is a bool, and it is true whenever _steps == _config.last_step().
      - If _agents is empty then _steps == 0 and _done is false.

    Representation exposure: none of the fields is returned. agents() and labels() give
    new tuples. step() and reset() return the simulator's raw observation dictionaries
    without copying them (see StepOutput); they are read-only by agreement.
    """

    def __init__(self, env: Any, config: ScenarioConfig) -> None:
        """Wraps a CC4 wrapper object. No episode has started yet.

        Requires: env has callable reset, step and action_labels; config is a ScenarioConfig.
        Ensures: agents() is empty, steps_taken() is 0 and is_done() is false.

        Args:
            env: The wrapper (or a fake with the same three methods).
            config: The scenario settings; steps limits the episode length.

        Raises:
            ValueError: if env lacks one of the three methods or config is not a ScenarioConfig.
        """
        for name in ("reset", "step", "action_labels"):
            if not callable(getattr(env, name, None)):
                raise ValueError(f"env must have a callable {name}()")
        if not isinstance(config, ScenarioConfig):
            raise ValueError("config must be a ScenarioConfig")
        self._env = env
        self._config = config
        self._agents: tuple[str, ...] = ()
        self._steps = 0
        self._done = False
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert isinstance(self._config, ScenarioConfig), "config must be a ScenarioConfig"
        assert isinstance(self._agents, tuple), "agents must be a tuple"
        assert all(isinstance(a, str) and a for a in self._agents), "bad defender name"
        assert list(self._agents) == sorted(set(self._agents)), "agents must be sorted and distinct"
        assert _is_int(self._steps) and 0 <= self._steps <= self._config.last_step(), \
            "step count out of range"
        assert isinstance(self._done, bool), "done must be a bool"
        assert self._done or self._steps < self._config.last_step(), \
            "the episode must be over at the last step"
        assert self._agents or (self._steps == 0 and not self._done), \
            "no episode has started, so nothing can have happened"
        return True

    def _unpack(self, reply: Any) -> tuple[Mapping, Mapping, Mapping, Mapping]:
        """Checks the wrapper's step reply and returns its four per-defender mappings."""
        if not isinstance(reply, tuple) or len(reply) != 5:
            raise ValueError("env.step() must return (obs, rewards, terminated, truncated, info)")
        parts = reply[:4]
        for label, part in zip(("observations", "rewards", "terminated", "truncated"), parts):
            if not isinstance(part, Mapping) or set(part) != set(self._agents):
                raise ValueError(f"env.step() {label} must have one entry per defender")
        return parts

    def reset(self) -> dict[str, Any]:
        """Starts a new episode.

        Requires: the wrapper's reset() returns (observations, info), where observations is a
        non-empty mapping from defender name to raw observation.
        Ensures: steps_taken() is 0, is_done() is false and agents() lists the defenders the
        wrapper reported, in sorted order. An episode in progress is abandoned.

        Returns:
            A new dictionary from defender name to the raw observation at the start.

        Raises:
            ValueError: if the wrapper's reply does not have that shape.
        """
        assert self._check_rep()
        reply = self._env.reset()
        if not isinstance(reply, tuple) or len(reply) != 2:
            raise ValueError("env.reset() must return (observations, info)")
        observations = reply[0]
        if not isinstance(observations, Mapping) or not observations:
            raise ValueError("env.reset() must return a non-empty mapping of observations")
        if not all(isinstance(name, str) and name for name in observations):
            raise ValueError("defender names must be non-empty strings")
        self._agents = tuple(sorted(observations))
        self._steps = 0
        self._done = False
        result = {name: observations[name] for name in self._agents}
        assert self._check_rep()
        return result

    def agents(self) -> tuple[str, ...]:
        """The defenders of the current episode.

        Requires: nothing.
        Ensures: the result is empty before the first reset() and a sorted tuple afterwards.

        Returns:
            The defenders' names.
        """
        assert self._check_rep()
        result = self._agents
        assert self._check_rep()
        return result

    def labels(self, agent: str) -> tuple[str, ...]:
        """The wrapper's action labels for one defender, in action-number order.

        Requires: reset() has been called and agent is one of agents().
        Ensures: the result is a new tuple of strings, one per action number.

        Args:
            agent: A defender's name.

        Returns:
            The labels, such as 'Sleep' or '[Invalid] Analyse some_host'.

        Raises:
            RuntimeError: if reset() has not been called.
            ValueError: if agent is unknown or the wrapper returns something that is not a
                list of strings.
        """
        assert self._check_rep()
        if not self._agents:
            raise RuntimeError("call reset() before labels()")
        if not isinstance(agent, str) or agent not in self._agents:
            raise ValueError(f"unknown defender {agent!r}")
        labels = self._env.action_labels(agent)
        if isinstance(labels, str) or not all(isinstance(x, str) for x in labels):
            raise ValueError("action_labels must return a list of strings")
        result = tuple(labels)
        assert self._check_rep()
        return result

    def step(self, actions: Mapping[str, int]) -> StepOutput:
        """Plays one environment step with one action number per defender.

        Requires: reset() has been called, the episode is not over, and actions has exactly
        one entry per defender, each an integer (not a bool) >= 0. The wrapper replies with
        (observations, rewards, terminated, truncated, info), each of the first four holding
        one entry per defender.
        Ensures: steps_taken() grows by 1. The episode is over (is_done()) when any defender
        is reported terminated or truncated, or when the last step of the scenario is
        reached. A call rejected because of its arguments does not reach the wrapper and
        changes nothing. If the wrapper's reply is malformed, the episode is marked over
        (the wrapper has moved on, so the two no longer agree) and ValueError is raised.

        Args:
            actions: The wrapper's action number for each defender.

        Returns:
            The raw observations, the rewards and whether the episode is over.

        Raises:
            RuntimeError: if reset() has not been called or the episode is already over.
            ValueError: if actions is not a mapping of one non-negative integer per defender,
                or the wrapper's reply does not have the expected shape.
        """
        assert self._check_rep()
        if not self._agents:
            raise RuntimeError("call reset() before step()")
        if self._done:
            raise RuntimeError("the episode is over: call reset() to start a new one")
        if not isinstance(actions, Mapping) or set(actions) != set(self._agents):
            raise ValueError(f"actions must be given for exactly {list(self._agents)}")
        for name in self._agents:
            if not _is_int(actions[name]) or actions[name] < 0:
                raise ValueError(f"action for {name!r} must be an integer >= 0")
        reply = self._env.step({name: actions[name] for name in self._agents})
        try:
            observations, rewards, terminated, truncated = self._unpack(reply)
        except ValueError:
            # The wrapper has moved on but we cannot read its answer, so the two no longer
            # agree. Close the episode rather than carry on with a wrong step count.
            self._done = True
            raise
        done = any(bool(v) for v in terminated.values()) or any(bool(v) for v in truncated.values())
        self._steps += 1
        if self._steps >= self._config.last_step():
            done = True
        self._done = done
        result = StepOutput(
            raw={name: observations[name] for name in self._agents},
            rewards={name: rewards[name] for name in self._agents},
            done=done,
        )
        assert self._check_rep()
        return result

    def steps_taken(self) -> int:
        """How many environment steps have been played in this episode.

        Requires: nothing.
        Ensures: the result is 0 right after reset() and never more than the scenario's last step.

        Returns:
            The number of successful step() calls since the last reset().
        """
        assert self._check_rep()
        result = self._steps
        assert self._check_rep()
        return result

    def is_done(self) -> bool:
        """Whether the episode is over.

        Requires: nothing.
        Ensures: the result is false right after reset() and stays true until the next reset().

        Returns:
            True when no more steps can be played.
        """
        assert self._check_rep()
        result = self._done
        assert self._check_rep()
        return result