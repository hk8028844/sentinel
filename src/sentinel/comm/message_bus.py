"""MessageBus: a thread-safe, two-phase exchange of eight-bit messages between defenders."""

from __future__ import annotations

from threading import Lock

from sentinel.model.message import BLUE_AGENTS, Message

_LOCK_TYPE = type(Lock())


class MessageBus:
    """Collects the messages the defenders send in one step and delivers them in the next.

    Defenders decide at the same time (possibly in different threads). If a message could be
    read in the same step it was sent, the result would depend on which thread ran first.
    The bus therefore works in two phases, like the CC4 message block: during a step,
    defenders post() messages, which are only staged; advance() then publishes everything that
    was staged at once and starts the next step. inbox() always shows the previous step's
    messages, so every defender sees the same thing no matter how the threads interleave.
    A lock makes each operation atomic (mutual exclusion).

    Abstraction function:
        AF(_staged, _delivered, _advances) is a bus that has completed _advances steps.
        _delivered[s] is the message that defender s sent in the last completed step, and
        _staged[s] is the message that defender s has sent in the step now in progress.
        A defender without an entry sent nothing. A message never reaches its own sender.

    Rep invariant:
      - _lock is a threading lock that guards every read and write of the other fields.
      - _staged and _delivered are dicts that map a blue defender name to a Message whose
        sender is that same name.
      - _advances is an integer >= 0.
      - _delivered is empty while _advances == 0.

    Representation exposure: none. Messages are immutable. post() stores the Message it is
    given, inbox() returns a new tuple, and the dicts and the lock are never returned.
    """

    def __init__(self) -> None:
        """Creates an empty bus with no step completed.

        Requires: nothing.
        Ensures: inbox() is empty for every defender, steps() is 0 and nothing is staged.
        """
        self._lock = Lock()
        self._staged: dict[str, Message] = {}
        self._delivered: dict[str, Message] = {}
        self._advances = 0
        with self._lock:
            assert self._check_rep()

    def _check_rep(self) -> bool:
        """Asserts the rep invariant; callers hold _lock when the bus may be shared."""
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        for table in (self._staged, self._delivered):
            assert isinstance(table, dict), "messages must be kept in dicts"
            assert all(
                key in BLUE_AGENTS and isinstance(m, Message) and m.sender == key
                for key, m in table.items()
            ), "every entry must map a defender to its own Message"
        assert isinstance(self._advances, int) and not isinstance(self._advances, bool) \
            and self._advances >= 0, "advances must be an integer >= 0"
        assert self._advances > 0 or not self._delivered, "nothing can be delivered before the first advance"
        return True

    def post(self, message: Message) -> None:
        """Stages a message for delivery at the next advance().

        Requires: message is a Message, and its sender has not already posted in this step.
        Ensures: the message is staged under its sender and is not yet visible to inbox();
        nothing else changes. A rejected call changes nothing.

        Args:
            message: The message to send. Its sender field names the sending defender.

        Raises:
            ValueError: if message is not a Message or its sender already posted in this step.
        """
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        with self._lock:
            assert self._check_rep()
            if not isinstance(message, Message):
                raise ValueError("message must be a Message")
            if message.sender in self._staged:
                raise ValueError(f"{message.sender} has already posted in this step")
            self._staged[message.sender] = message
            assert self._check_rep()

    def inbox(self, receiver: str) -> tuple[Message, ...]:
        """The messages that the other defenders sent in the last completed step.

        Requires: receiver is one of blue_agent_0 to blue_agent_4.
        Ensures: the result is a new tuple with at most one Message per other defender, in the
        order of blue_agent_0 to blue_agent_4, and never contains a message sent by receiver.
        It is empty before the first advance(). Staged messages are not included.

        Args:
            receiver: The defender reading its messages.

        Returns:
            The delivered messages addressed to receiver, ordered by sender.

        Raises:
            ValueError: if receiver is not a blue defender.
        """
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        with self._lock:
            assert self._check_rep()
            if not isinstance(receiver, str) or receiver not in BLUE_AGENTS:
                raise ValueError(f"unknown defender {receiver!r}")
            result = tuple(
                self._delivered[name] for name in BLUE_AGENTS
                if name != receiver and name in self._delivered
            )
            assert self._check_rep()
            return result

    def advance(self) -> None:
        """Ends the current step: the staged messages become the delivered ones.

        Requires: nothing.
        Ensures: the delivered messages are exactly those staged so far (older delivered
        messages are dropped), nothing is staged, and steps() grows by 1. The switch happens
        under the lock, so no reader sees a half-finished step.
        """
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        with self._lock:
            assert self._check_rep()
            self._delivered = self._staged
            self._staged = {}
            self._advances += 1
            assert self._check_rep()

    def steps(self) -> int:
        """How many steps the bus has completed.

        Requires: nothing.
        Ensures: the result is >= 0 and equals the number of advance() calls so far.

        Returns:
            The number of completed steps.
        """
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        with self._lock:
            assert self._check_rep()
            result = self._advances
            assert self._check_rep()
            return result

    def pending(self) -> int:
        """How many messages are staged and waiting for the next advance().

        Requires: nothing.
        Ensures: the result is between 0 and 5 and does not change the bus.

        Returns:
            The number of staged messages.
        """
        assert isinstance(self._lock, _LOCK_TYPE), "lock must be a threading lock"
        with self._lock:
            assert self._check_rep()
            result = len(self._staged)
            assert self._check_rep()
            return result