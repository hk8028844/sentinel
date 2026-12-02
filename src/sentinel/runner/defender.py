"""Defender: turns one Observation into the action number to send for one blue agent."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Protocol

from sentinel.model.action import Action, ActionType
from sentinel.model.observation import Observation
from sentinel.runner.action_catalog import ActionCatalog


class DefenderPolicy(Protocol):
    """Decides what a defender wants to do. The DSL engine will implement this."""

    def decide(self, observation: Observation) -> Action:
        """The action the defender wants to take after seeing this observation.

        Requires: observation is the defender's current Observation and the defender is
        not busy.
        Ensures: the result is an Action (it may be one the catalog cannot send; the
        Defender replaces such an action with Sleep).

        Args:
            observation: What the defender knows now.

        Returns:
            The wanted action.
        """
        ...


class SleepPolicy:
    """The do-nothing baseline: always asks for Sleep.

    Abstraction function: AF() is the policy 'never do anything'.
    Rep invariant: none (the object holds no state).
    Representation exposure: none, since there is nothing to expose.
    """

    def decide(self, observation: Observation) -> Action:
        """Always asks for Sleep.

        Requires: nothing.
        Ensures: the result is Action(SLEEP), whatever the observation says.

        Args:
            observation: Ignored.

        Returns:
            Action(SLEEP).
        """
        return Action(ActionType.SLEEP)


@dataclass(frozen=True)
class Move:
    """What a Defender sends to the environment for one step.

    Abstraction function:
        AF(index, action, replaced, skipped) is the number `index` sent to CybORG for
        this step. `action` is what the policy asked for (or Sleep when busy);
        `replaced` says Sleep was sent instead of it, `skipped` says the policy was
        not asked.

    Rep invariant:
      - index is an integer >= 0 (the wrapper's action number), not a bool.
      - action is an Action.
      - replaced and skipped are never both true.

    Representation exposure: none. The fields are an int, an immutable Action and two
    bools, and the dataclass is frozen.
    """

    index: int
    action: Action
    replaced: bool = False
    skipped: bool = False

    def _rep_error(self) -> Optional[str]:
        """The first broken rep-invariant clause as text, or None if the rep is sound."""
        if isinstance(self.index, bool) or not isinstance(self.index, int) or self.index < 0:
            return "index must be an integer >= 0"
        if not isinstance(self.action, Action):
            return "action must be an Action"
        if self.replaced and self.skipped:
            return "a move cannot be both replaced and skipped"
        return None

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        problem = self._rep_error()
        assert problem is None, f"Move rep invariant broken: {problem}"
        return True

    def __post_init__(self) -> None:
        """Rejects a Move that breaks the rep invariant.

        Requires: nothing about the arguments (they are checked here).
        Ensures: the new Move satisfies the rep invariant.

        Raises:
            ValueError: if any field breaks the rep invariant.
        """
        problem = self._rep_error()
        if problem is not None:
            raise ValueError(problem)
        assert self._check_rep()


class Defender:
    """One blue agent: a name, its ActionCatalog and a DefenderPolicy.

    While the defender is busy (its last action is still running) CybORG drops any
    action it is sent, so the policy is not asked and Sleep is sent.

    Abstraction function:
        AF(_agent, _catalog, _policy) is the blue agent called _agent, which picks its
        moves with _policy and can only send what _catalog lists as usable.

    Rep invariant:
      - _agent is a non-empty string.
      - _catalog is an ActionCatalog.
      - _policy has a callable decide method.

    Representation exposure: the name is a str (immutable). The catalog is immutable in
    practice (its getters return ints and tuples). The policy is supplied by the caller
    and is not copied, because it is behaviour, not data; the Defender never returns it.
    """

    def __init__(self, agent: str, catalog: ActionCatalog, policy: DefenderPolicy) -> None:
        """Creates a defender.

        Requires: agent is a non-empty string, catalog is an ActionCatalog and policy
        has a decide(observation) method.
        Ensures: the defender satisfies the rep invariant and agent() returns the name.

        Args:
            agent: The blue agent's name, such as 'blue_agent_0'.
            catalog: That agent's ActionCatalog.
            policy: The policy that chooses its actions.

        Raises:
            ValueError: if agent is not a non-empty string.
        """
        if not isinstance(agent, str) or not agent:
            raise ValueError("agent must be a non-empty string")
        self._agent = agent
        self._catalog = catalog
        self._policy = policy
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert isinstance(self._agent, str) and self._agent, "agent must be a non-empty string"
        assert isinstance(self._catalog, ActionCatalog), "catalog must be an ActionCatalog"
        assert callable(getattr(self._policy, "decide", None)), "policy needs a decide method"
        return True

    @property
    def agent(self) -> str:
        """The blue agent's name.

        Requires: nothing.
        Ensures: the result is a non-empty string and never changes.

        Returns:
            The agent name.
        """
        assert self._check_rep()
        result = self._agent
        assert self._check_rep()
        return result

    def choose(self, observation: Observation) -> Move:
        """The Move for this step.

        Requires: observation.agent equals this defender's name.
        Ensures: if the defender is busy, the result sends Sleep with skipped=True and
        the policy is not asked. Otherwise the policy is asked exactly once; the result
        sends the action's number, or Sleep with replaced=True if it is not usable. The
        number is always usable.

        Args:
            observation: The defender's current Observation.

        Returns:
            The Move to send.

        Raises:
            ValueError: if the observation is for another agent, or the policy does not
                return an Action.
        """
        assert self._check_rep()
        if observation.agent != self._agent:
            raise ValueError(f"observation is for {observation.agent!r}, not {self._agent!r}")
        sleep = Action(ActionType.SLEEP)
        if observation.busy:
            move = Move(self._catalog.sleep_index(), sleep, skipped=True)
        else:
            action = self._policy.decide(observation)
            if not isinstance(action, Action):
                raise ValueError("the policy must return an Action")
            index, replaced = self._catalog.index_or_sleep(action)
            move = Move(index, action, replaced=replaced)
        assert self._check_rep()
        return move
