"""Message values and codec boundaries, round trips, and observation compatibility."""

from dataclasses import FrozenInstanceError

import pytest

from sentinel.comm.message_codec import MessageCodec
from sentinel.model.message import BLUE_AGENTS, MESSAGE_BITS, Message
from sentinel.runner.observation_builder import ObservationBuilder


def bits(value):
    return tuple(bool(value & (1 << shift)) for shift in range(7, -1, -1))


def test_message_keeps_its_sender_and_eight_bits():
    item = Message("blue_agent_0", bits(129))
    assert item.sender == "blue_agent_0"
    assert item.payload == (True, False, False, False, False, False, False, True)
    assert MESSAGE_BITS == 8
    assert item._check_rep() is True


@pytest.mark.parametrize("sender", ["", " ", "blue_agent_5", "red_agent_0", None, 0, []])
def test_message_rejects_an_unknown_sender(sender):
    with pytest.raises(ValueError):
        Message(sender, bits(0))


@pytest.mark.parametrize("payload", [
    (), (False,) * 7, (False,) * 9, [False] * 8, (0,) * 8,
    (None,) * 8, "00000000", None,
])
def test_message_requires_an_immutable_tuple_of_eight_bools(payload):
    with pytest.raises(ValueError):
        Message("blue_agent_0", payload)


def test_message_and_payload_are_immutable():
    item = Message("blue_agent_0", bits(1))
    with pytest.raises(FrozenInstanceError):
        item.sender = "blue_agent_1"
    with pytest.raises(FrozenInstanceError):
        item.payload = bits(2)
    with pytest.raises(TypeError):
        item.payload[0] = True


@pytest.mark.parametrize("value", range(256))
def test_every_payload_round_trips_for_every_blue_agent(value):
    codec = MessageCodec()
    for sender in BLUE_AGENTS:
        original = Message(sender, bits(value))
        encoded = codec.encode(original)
        assert encoded == bits(value)
        assert codec.decode(sender, encoded) == original
        assert codec.decode(sender, [int(bit) for bit in encoded]) == original


def test_decode_copies_mutable_payload_and_normalizes_binary_integers():
    raw = [1, 0, False, 1, True, 0, 0, 1]
    decoded = MessageCodec().decode("blue_agent_2", raw)
    raw.clear()
    assert decoded == Message("blue_agent_2", (True, False, False, True, True, False, False, True))
    assert all(type(bit) is bool for bit in decoded.payload)


@pytest.mark.parametrize("bad", [-1, 2, 0.0, 1.0, "0", "1", None, [], object()])
def test_decode_rejects_non_binary_values_instead_of_coercing_truthiness(bad):
    with pytest.raises(ValueError):
        MessageCodec().decode("blue_agent_0", [bad] + [False] * 7)


@pytest.mark.parametrize("payload", [
    [], [0] * 7, [0] * 9, None, "00000000", bytes(8), {0: False}, 5,
])
def test_decode_rejects_wrong_shapes_and_non_sequences(payload):
    with pytest.raises(ValueError):
        MessageCodec().decode("blue_agent_0", payload)


def test_decode_rejects_an_unknown_sender():
    with pytest.raises(ValueError):
        MessageCodec().decode("blue_agent_9", bits(0))


@pytest.mark.parametrize("message", [None, {}, bits(0), "message"])
def test_encode_rejects_non_messages(message):
    with pytest.raises(ValueError):
        MessageCodec().encode(message)


@pytest.mark.parametrize("receiver", BLUE_AGENTS)
def test_four_message_blocks_match_the_other_defenders_in_supplied_order(receiver):
    codec = MessageCodec()
    senders = tuple(agent for agent in BLUE_AGENTS if agent != receiver)
    messages = tuple(Message(sender, bits(i)) for i, sender in enumerate(senders))
    block = codec.pack(messages)
    assert len(block) == 4
    assert all(len(payload) == 8 for payload in block)
    assert block == tuple(message.payload for message in messages)
    assert codec.unpack(block, senders) == messages


def test_block_order_is_preserved_without_sorting_sender_metadata():
    codec = MessageCodec()
    messages = (Message("blue_agent_4", bits(200)), Message("blue_agent_0", bits(17)))
    block = codec.pack(messages)
    assert block == (bits(200), bits(17))
    assert codec.unpack(block, ("blue_agent_4", "blue_agent_0")) == messages


def test_empty_block_represents_absent_messages_without_inventing_senders():
    codec = MessageCodec()
    assert codec.pack(()) == ()
    assert codec.unpack((), ()) == ()


def test_partial_block_uses_explicit_sender_context():
    decoded = MessageCodec().unpack((bits(32),), ("blue_agent_4",))
    assert decoded == (Message("blue_agent_4", bits(32)),)


def test_zero_payloads_are_preserved_as_messages():
    senders = BLUE_AGENTS[:4]
    decoded = MessageCodec().unpack((bits(0),) * 4, senders)
    assert tuple(message.sender for message in decoded) == senders
    assert all(message.payload == bits(0) for message in decoded)


def test_pack_and_unpack_do_not_keep_mutable_input_collections():
    codec = MessageCodec()
    messages = [Message("blue_agent_0", bits(1)), Message("blue_agent_1", bits(2))]
    packed = codec.pack(messages)
    messages.clear()
    assert packed == (bits(1), bits(2))
    raw = [[int(bit) for bit in payload] for payload in packed]
    senders = ["blue_agent_0", "blue_agent_1"]
    decoded = codec.unpack(raw, senders)
    raw[0][0] = 1
    raw.clear()
    senders.clear()
    assert decoded == (Message("blue_agent_0", bits(1)), Message("blue_agent_1", bits(2)))


@pytest.mark.parametrize("messages", [
    None, "messages", {}, [None], [bits(0)],
    [Message(sender, bits(0)) for sender in BLUE_AGENTS],
    [Message("blue_agent_0", bits(0)), Message("blue_agent_0", bits(1))],
])
def test_pack_rejects_invalid_members_duplicates_and_oversized_blocks(messages):
    with pytest.raises(ValueError):
        MessageCodec().pack(messages)


@pytest.mark.parametrize("block,senders", [
    (None, ()), ("block", ()), ({}, ()),
    ((bits(0),), None), ((bits(0),), "blue_agent_0"),
    ((bits(0),), ()), ((), ("blue_agent_0",)),
    ((bits(0),), ("blue_agent_5",)), ((bits(0),), ([],)),
    ((bits(0), bits(1)), ("blue_agent_0", "blue_agent_0")),
    ((bits(0),) * 5, BLUE_AGENTS),
    (((False,) * 7,), ("blue_agent_0",)),
    (([False] * 7 + [2],), ("blue_agent_0",)),
])
def test_unpack_rejects_malformed_blocks_or_sender_context(block, senders):
    with pytest.raises(ValueError):
        MessageCodec().unpack(block, senders)


@pytest.mark.parametrize("field,value", [
    ("sender", "blue_agent_9"), ("payload", [False] * 8),
    ("payload", (False,) * 7), ("payload", (0,) * 8),
])
def test_corrupted_message_is_detected_before_encoding(field, value):
    item = Message("blue_agent_0", bits(0))
    object.__setattr__(item, field, value)
    codec = MessageCodec()
    with pytest.raises(AssertionError):
        item._check_rep()
    with pytest.raises(AssertionError):
        codec.encode(item)
    with pytest.raises(AssertionError):
        codec.pack((item,))


def test_codec_can_be_reused_after_rejecting_bad_input():
    codec = MessageCodec()
    with pytest.raises(ValueError):
        codec.unpack((bits(0),), ())
    assert codec.unpack((bits(7),), ("blue_agent_3",)) == (Message("blue_agent_3", bits(7)),)
    assert codec._check_rep() is True


def test_codec_unpacks_the_existing_observation_builders_message_block():
    raw = {"message": [
        [1, 0, 0, 0, 0, 0, 0, 0], [0] * 8, [0, 1, 0, 0, 0, 0, 0, 0], [1] * 8,
    ]}
    observation = ObservationBuilder().build(raw, "blue_agent_1", 1)
    senders = ("blue_agent_0", "blue_agent_2", "blue_agent_3", "blue_agent_4")
    messages = MessageCodec().unpack(observation.messages, senders)
    assert messages == tuple(Message(sender, bits(value)) for sender, value in zip(senders, (128, 0, 64, 255)))
    assert MessageCodec().pack(messages) == observation.messages
    assert raw["message"][0][0] == 1


def test_codec_accepts_the_reset_observations_absent_messages():
    observation = ObservationBuilder().build({}, "blue_agent_0", 0)
    assert MessageCodec().unpack(observation.messages, ()) == ()
