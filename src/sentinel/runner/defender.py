"""Defender: turns one Observation into the action number to send for one blue agent."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from sentinel.model.action import Action, ActionType
from sentinel.model.observation import Observation
from sentinel.runner.action_catalog import ActionCatalog


class Policy(Protocol):
    """Decides what a defender wants to do. The DSL engine will implement this."""

    def decide(self, observation: Observation) -> Action:
        """The action the defender wants to take after seeing this observation."""
        ...


class SleepPolicy:
    """The do-nothing baseline: always asks for Sleep."""

    def decide(self, observation: Observation) -> Action:
        return Action(ActionType.SLEEP)


@dataclass(frozen=True)
class Move:
    """What a Defender sends to the environment for one step.

    Invariants (checked on creation):
      - index is an integer >= 0 (the wrapper's action number).
      - action is an Action: what the policy asked for, or Sleep if the defender was busy.
      - replaced: the policy asked for an action that was not usable, so Sleep was sent
        instead (FR-10). It is kept so the caller can log it.
      - skipped: the defender was busy, so the policy was not asked.
      - replaced and skipped are never both true.
    """

    index: int
    action: Action
    replaced: bool = False
    skipped: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.index, bool) or not isinstance(self.index, int) or self.index < 0:
            raise ValueError("index must be an integer >= 0")
        if not isinstance(self.action, Action):
            raise ValueError("action must be an Action")
        if self.replaced and self.skipped:
            raise ValueError("a move cannot be both replaced and skipped")


class Defender:
    """One blue agent: a name, its ActionCatalog and a Policy.

    While the defender is busy (its last action is still running) CybORG drops any
    action it is sent, so the policy is not asked and Sleep is sent.
    """

    def __init__(self, agent: str, catalog: ActionCatalog, policy: Policy) -> None:
        if not isinstance(agent, str) or not agent:
            raise ValueError("agent must be a non-empty string")
        self._agent = agent
        self._catalog = catalog
        self._policy = policy

    @property
    def agent(self) -> str:
        return self._agent

    def choose(self, observation: Observation) -> Move:
        """The Move for this step. Raises ValueError if the observation is for another
        agent or the policy does not return an Action."""
        if observation.agent != self._agent:
            raise ValueError(f"observation is for {observation.agent!r}, not {self._agent!r}")
        sleep = Action(ActionType.SLEEP)
        if observation.busy:
            return Move(self._catalog.sleep_index(), sleep, skipped=True)
        action = self._policy.decide(observation)
        if not isinstance(action, Action):
            raise ValueError("the policy must return an Action")
        index, replaced = self._catalog.index_or_sleep(action)
        return Move(index, action, replaced=replaced)