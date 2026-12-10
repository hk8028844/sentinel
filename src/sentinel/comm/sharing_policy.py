"""SharingPolicy: a policy wrapper that lets a defender tell the others what it saw (FR-14)."""

from __future__ import annotations

from typing import Any

from sentinel.model.message import MESSAGE_BITS, Message
from sentinel.model.action import Action
from sentinel.model.observation import Observation

ALERT_BIT = 0
FINDING_BIT = 1


class SharingPolicy:
    """Wraps another policy. It decides exactly like the inner policy, and also talks.

    Message layout (eight bits, the size CC4 allows):
      - bit 0 (ALERT_BIT): "I saw at least one alert this step".
      - bit 1 (FINDING_BIT): "an Analyse of mine found a suspicious file this step".
      - bits 2 to 7: unused, always False.

    The EpisodeRunner (with messaging=True) calls receive() with the messages the other
    defenders sent in the previous step, then decide(), then compose() and posts the result on
    a MessageBus. The wrapper never changes the action the inner policy chooses, so adding it
    cannot change a score; it only makes the information available to other defenders.

    Abstraction function:
        AF(_inner, _heard) is a defender that decides like _inner and whose latest inbox
        (the messages of the other defenders from the previous step) is _heard.

    Rep invariant:
      - _inner has a callable decide().
      - _heard is a tuple of Message (empty before the first receive()).

    Representation exposure: none. _heard is a tuple of immutable Messages and is replaced,
    never changed in place. heard() returns that tuple. The inner policy is never returned.
    """

    def __init__(self, inner: Any) -> None:
        """Wraps a policy.

        Requires: inner has a callable decide(observation) method.
        Ensures: heard() is empty and decide() gives the same answers as inner.decide().

        Args:
            inner: The policy that makes the real decisions.

        Raises:
            ValueError: if inner has no callable decide().
        """
        if not callable(getattr(inner, "decide", None)):
            raise ValueError("inner must have a decide(observation) method")
        self._inner = inner
        self._heard: tuple[Message, ...] = ()
        assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant. Returns True so it can be used as assert self._check_rep()."""
        assert callable(getattr(self._inner, "decide", None)), "inner policy must have decide()"
        assert isinstance(self._heard, tuple), "heard must be a tuple"
        assert all(isinstance(m, Message) for m in self._heard), "heard must hold only Messages"
        return True

    def decide(self, observation: Observation) -> Action:
        """The action the inner policy chooses.

        Requires: observation is acceptable to the inner policy.
        Ensures: the result is exactly what inner.decide(observation) returned, and the inner
        policy was asked once.

        Args:
            observation: The defender's view of the current step.

        Returns:
            The inner policy's action.
        """
        assert self._check_rep()
        result = self._inner.decide(observation)
        assert self._check_rep()
        return result

    def compose(self, observation: Observation) -> Message:
        """The message this defender sends after seeing this observation.

        Requires: observation is an Observation for one of blue_agent_0 to blue_agent_4.
        Ensures: the result is a Message from observation.agent; bit 0 is set exactly when
        observation.events is not empty, bit 1 exactly when observation.findings is not empty,
        and the other six bits are False. An all-zero message is still returned.

        Args:
            observation: The defender's view of the current step.

        Returns:
            The eight-bit message to post on the bus.

        Raises:
            ValueError: if observation is not an Observation, or its agent is not a blue defender.
        """
        assert self._check_rep()
        if not isinstance(observation, Observation):
            raise ValueError("observation must be an Observation")
        bits = [False] * MESSAGE_BITS
        bits[ALERT_BIT] = bool(observation.events)
        bits[FINDING_BIT] = bool(observation.findings)
        result = Message(observation.agent, tuple(bits))
        assert self._check_rep()
        return result

    def receive(self, messages: tuple[Message, ...]) -> None:
        """Stores the messages the other defenders sent in the previous step.

        Requires: messages is a tuple of Message.
        Ensures: heard() equals messages (older messages are forgotten). A rejected call changes
        nothing.

        Args:
            messages: The inbox for this step, in the order the bus delivers it.

        Raises:
            ValueError: if messages is not a tuple, or holds something that is not a Message.
        """
        assert self._check_rep()
        if not isinstance(messages, tuple) or not all(isinstance(m, Message) for m in messages):
            raise ValueError("messages must be a tuple of Message")
        self._heard = messages
        assert self._check_rep()

    def heard(self) -> tuple[Message, ...]:
        """The messages received most recently.

        Requires: nothing.
        Ensures: the result is an immutable tuple, empty before the first receive().

        Returns:
            The latest inbox.
        """
        assert self._check_rep()
        result = self._heard
        assert self._check_rep()
        return result

    def alerts_heard(self) -> int:
        """How many of the latest messages said "I saw an alert".

        Requires: nothing.
        Ensures: the result is between 0 and len(heard()).

        Returns:
            The number of heard messages whose bit 0 is set.
        """
        assert self._check_rep()
        result = sum(1 for m in self._heard if m.payload[ALERT_BIT])
        assert self._check_rep()
        return result
