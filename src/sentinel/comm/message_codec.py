"""Conversion between Message values and immutable blocks of up to four payloads."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar

from sentinel.model.message import BLUE_AGENTS, MESSAGE_BITS, Message

_T = TypeVar("_T")
_MAX_MESSAGES = len(BLUE_AGENTS) - 1


def _copy_sequence(value: Sequence[_T], limit: int, name: str) -> tuple[_T, ...]:
    """Copies a bounded sequence and rejects text, bytes and non-sequences."""
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        raise ValueError(f"{name} must be a sequence")
    if len(value) > limit:
        raise ValueError(f"{name} must contain at most {limit} items")
    return tuple(value)


def _copy_payload(payload: Sequence[bool | int]) -> tuple[bool, ...]:
    """Validates eight Python bools or binary ints and copies them into bools."""
    bits = _copy_sequence(payload, MESSAGE_BITS, "payload")
    if len(bits) != MESSAGE_BITS:
        raise ValueError("payload must contain exactly eight bits")
    if any(not isinstance(bit, (bool, int)) or bit not in (0, 1) for bit in bits):
        raise ValueError("payload bits must be bools or integers 0 and 1")
    return tuple(bool(bit) for bit in bits)


class MessageCodec:
    """Packs and unpacks CC4 message payloads while preserving sender context.

    Requires: nothing.
    Ensures: operations return immutable values and do not change their inputs.

    Abstraction function:
        AF() is a stateless translator between Message values and eight-bit payloads.
        A complete received block has four payloads, one per other defender. Empty
        blocks and smaller blocks are supported for absent or unavailable messages.
        The caller supplies each sender in the same order as the received payloads.

    Rep invariant: none; the codec holds no mutable state.

    Representation exposure: none. Inputs are copied or already immutable, and results
    contain only tuples, bools and frozen Messages. The codec performs no routing and
    does not infer sender identities or the policy meaning of payload bits.
    """

    def _check_rep(self) -> bool:
        """Returns True; the stateless codec has no representation to corrupt."""
        return True

    def encode(self, message: Message) -> tuple[bool, ...]:
        """Returns the message's eight payload bits, without sender metadata.

        Requires: message is a valid Message.
        Ensures: the result equals message.payload, is immutable, and contains all
        eight bits in their original order. message is unchanged.

        Args:
            message: The message to encode.

        Returns:
            An immutable tuple of eight bools.

        Raises:
            ValueError: if message is not a Message.
        """
        assert self._check_rep()
        if not isinstance(message, Message):
            raise ValueError("message must be a Message")
        assert message._check_rep()
        result = message.payload
        assert self._check_rep()
        return result

    def decode(self, sender: str, payload: Sequence[bool | int]) -> Message:
        """Attaches known sender metadata to a copied, validated payload.

        Requires: sender names a blue defender; payload contains eight Python bools
        or integers 0 and 1. Raw NumPy data is normalized by the environment adapter
        or ObservationBuilder before calling this method.
        Ensures: returns an immutable Message with the same bits, normalized to bools;
        changing a caller-owned payload list later cannot affect the Message.

        Args:
            sender: The identity supplied by the receiving context.
            payload: The eight bits to decode.

        Returns:
            A valid immutable Message.

        Raises:
            ValueError: if sender or payload is invalid.
        """
        assert self._check_rep()
        result = Message(sender, _copy_payload(payload))
        assert self._check_rep()
        return result

    def pack(self, messages: Sequence[Message]) -> tuple[tuple[bool, ...], ...]:
        """Packs a complete or partial received-message block in supplied order.

        Requires: messages contains zero to four valid Messages with distinct senders.
        Ensures: returns their encoded payloads in the same order; sender metadata is
        not transmitted. Inputs are unchanged and all-zero messages are retained.

        Args:
            messages: Messages in the intended block order.

        Returns:
            An immutable block of zero to four eight-bit payloads.

        Raises:
            ValueError: if messages is not a sequence, contains non-Messages, repeats
                a sender or has more than four entries.
        """
        assert self._check_rep()
        items = _copy_sequence(messages, _MAX_MESSAGES, "messages")
        for message in items:
            if not isinstance(message, Message):
                raise ValueError("messages must contain only Message objects")
            assert message._check_rep()
        if len({message.sender for message in items}) != len(items):
            raise ValueError("message senders must be distinct")
        result = tuple(self.encode(message) for message in items)
        assert self._check_rep()
        return result

    def unpack(
        self,
        block: Sequence[Sequence[bool | int]],
        senders: Sequence[str],
    ) -> tuple[Message, ...]:
        """Unpacks payloads using an explicit sender for each received position.

        Requires: block has zero to four valid eight-bit payloads; senders has the
        same length and lists distinct blue defenders in the actual receive order.
        Ensures: returns one Message per payload in supplied order, preserving all
        bits and zero payloads. No mutable input is retained and empty inputs give ().

        Args:
            block: The received payload block, such as Observation.messages.
            senders: Known sender identities in that block's order.

        Returns:
            A tuple of immutable Messages.

        Raises:
            ValueError: if an input is not a sequence, lengths differ or exceed four,
                sender identities are unknown or repeated, or a payload is invalid.
        """
        assert self._check_rep()
        payloads = _copy_sequence(block, _MAX_MESSAGES, "block")
        names = _copy_sequence(senders, _MAX_MESSAGES, "senders")
        if len(payloads) != len(names):
            raise ValueError("each payload must have exactly one sender")
        if any(not isinstance(sender, str) or sender not in BLUE_AGENTS for sender in names):
            raise ValueError("senders must name blue defenders")
        if len(set(names)) != len(names):
            raise ValueError("senders must be distinct")
        result = tuple(self.decode(sender, payload) for sender, payload in zip(names, payloads))
        assert self._check_rep()
        return result
