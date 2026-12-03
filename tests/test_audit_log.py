"""AuditLog behavior, input partitions, representation checks, and concurrent access."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from threading import Barrier

import pytest

from sentinel.model.action import Action, ActionType
from sentinel.model.observation import Observation
from sentinel.report.audit_log import AuditEntry, AuditLog
from sentinel.runner.action_catalog import ActionCatalog
from sentinel.runner.defender import Defender, SleepPolicy


def entry(**overrides):
    fields = dict(
        step=0,
        agent="blue_agent_0",
        action=Action(ActionType.ANALYSE, "host_0"),
        reason="Investigate a new alert",
    )
    fields.update(overrides)
    return AuditEntry(**fields)


def test_entry_keeps_the_requested_action_and_reason():
    item = entry()
    assert item.step == 0
    assert item.agent == "blue_agent_0"
    assert item.reason == "Investigate a new alert"
    assert item.action == Action(ActionType.ANALYSE, "host_0")
    assert item.sent_action == item.action
    assert item.replaced is False
    assert item.skipped is False


def test_replacement_preserves_the_request_but_reports_sleep_as_sent():
    item = entry(replaced=True)
    assert item.action.label() == "Analyse host_0"
    assert item.sent_action.label() == "Sleep"


def test_busy_entry_reports_sleep_and_skipped_policy():
    item = entry(action=Action(ActionType.SLEEP), skipped=True, reason="Previous action is running")
    assert item.sent_action == Action(ActionType.SLEEP)
    assert item.skipped is True
    assert item.replaced is False


def test_traffic_entries_preserve_both_subnets():
    first = entry(action=Action(ActionType.BLOCK_TRAFFIC, "protected", "internet"))
    second = entry(action=Action(ActionType.BLOCK_TRAFFIC, "protected", "admin"))
    assert first != second
    assert first.sent_action.label() == "BlockTrafficZone protected <- internet"
    assert second.sent_action.label() == "BlockTrafficZone protected <- admin"


@pytest.mark.parametrize("bad", [-1, True, False, 1.5, "0", None])
def test_entry_rejects_an_invalid_step(bad):
    with pytest.raises(ValueError):
        entry(step=bad)


@pytest.mark.parametrize("field", ["agent", "reason"])
@pytest.mark.parametrize("bad", ["", " \t\n", None, 5, []])
def test_entry_rejects_missing_or_invalid_text(field, bad):
    with pytest.raises(ValueError):
        entry(**{field: bad})


@pytest.mark.parametrize("bad", [None, "Sleep", ActionType.SLEEP, {}])
def test_entry_rejects_a_non_action(bad):
    with pytest.raises(ValueError):
        entry(action=bad)


@pytest.mark.parametrize("field", ["replaced", "skipped"])
@pytest.mark.parametrize("bad", [0, 1, "False", None])
def test_entry_requires_boolean_flags(field, bad):
    with pytest.raises(ValueError):
        entry(**{field: bad})


def test_entry_cannot_be_replaced_and_skipped():
    with pytest.raises(ValueError):
        entry(action=Action(ActionType.SLEEP), replaced=True, skipped=True)


def test_skipped_entry_cannot_claim_a_new_action_was_requested():
    with pytest.raises(ValueError):
        entry(skipped=True)


@pytest.mark.parametrize("field,value", [
    ("step", 1), ("agent", "other"), ("action", Action(ActionType.SLEEP)),
    ("reason", "Changed"), ("replaced", True), ("skipped", True),
])
def test_entry_fields_are_immutable(field, value):
    item = entry()
    with pytest.raises(FrozenInstanceError):
        setattr(item, field, value)


def test_new_log_is_empty():
    log = AuditLog()
    assert log.entries() == ()
    assert log._check_rep() is True


def test_log_keeps_recording_order_and_repeated_entries():
    log = AuditLog()
    first = entry(step=2)
    second = entry(step=1, agent="blue_agent_1")
    log.record(first)
    log.record(second)
    log.record(first)
    assert log.entries() == (first, second, first)


def test_snapshot_is_immutable_and_does_not_grow_with_the_log():
    log = AuditLog()
    first = entry()
    log.record(first)
    snapshot = log.entries()
    log.record(entry(step=1))
    assert snapshot == (first,)
    assert len(log.entries()) == 2
    with pytest.raises(TypeError):
        snapshot[0] = entry(step=5)
    with pytest.raises(FrozenInstanceError):
        snapshot[0].action.target = "other_host"


@pytest.mark.parametrize("bad", [None, {}, [], "decision", Action(ActionType.SLEEP)])
def test_record_rejects_non_entries_without_changing_the_log(bad):
    log = AuditLog()
    first = entry()
    log.record(first)
    with pytest.raises(ValueError):
        log.record(bad)
    assert log.entries() == (first,)
    log.record(entry(step=1))
    assert len(log.entries()) == 2


@pytest.mark.parametrize("field,value", [
    ("step", -1), ("agent", ""), ("action", "Sleep"), ("reason", ""),
    ("replaced", 1), ("skipped", True),
])
def test_entry_checks_detect_corrupted_fields(field, value):
    item = entry()
    object.__setattr__(item, field, value)
    with pytest.raises(AssertionError):
        item._check_rep()
    with pytest.raises(AssertionError):
        item.sent_action


def test_entry_rejects_an_action_with_a_broken_representation():
    action = Action(ActionType.ANALYSE, "host_0")
    object.__setattr__(action, "target", None)
    with pytest.raises(ValueError):
        entry(action=action)


def test_nested_action_corruption_is_detected_after_recording():
    log = AuditLog()
    item = entry()
    log.record(item)
    object.__setattr__(item.action, "target", None)
    with pytest.raises(AssertionError):
        log.entries()


@pytest.mark.parametrize("bad", [None, (), ["not an entry"]])
@pytest.mark.parametrize("operation", ["record", "entries"])
def test_public_log_operations_check_the_representation(bad, operation):
    log = AuditLog()
    log._entries = bad
    with pytest.raises(AssertionError):
        if operation == "record":
            log.record(entry())
        else:
            log.entries()


@pytest.mark.parametrize("bad", [None, False, object()])
@pytest.mark.parametrize("operation", ["record", "entries"])
def test_public_log_operations_detect_a_broken_lock(bad, operation):
    log = AuditLog()
    log._lock = bad
    with pytest.raises(AssertionError, match="lock"):
        if operation == "record":
            log.record(entry())
        else:
            log.entries()


def test_same_decisions_produce_equal_logs():
    first = AuditLog()
    second = AuditLog()
    for step in range(3):
        first.record(entry(step=step))
        second.record(entry(step=step))
    assert first.entries() == second.entries()


def test_entries_can_record_real_defender_results():
    class UnusablePolicy:
        def decide(self, observation):
            return Action(ActionType.ANALYSE, "unknown_host")

    catalog = ActionCatalog(["Sleep"])
    log = AuditLog()
    observation = Observation(step=1, agent="blue_agent_0", phase=0)
    for policy in (SleepPolicy(), UnusablePolicy()):
        move = Defender(observation.agent, catalog, policy).choose(observation)
        log.record(entry(
            step=observation.step,
            agent=observation.agent,
            action=move.action,
            replaced=move.replaced,
            skipped=move.skipped,
        ))
    normal, replaced = log.entries()
    assert normal.sent_action == Action(ActionType.SLEEP)
    assert normal.replaced is False
    assert replaced.action == Action(ActionType.ANALYSE, "unknown_host")
    assert replaced.sent_action == Action(ActionType.SLEEP)
    assert replaced.replaced is True


def test_concurrent_writers_and_readers_preserve_entries_and_snapshots():
    log = AuditLog()
    start = Barrier(5)

    def write(agent):
        snapshots = []
        start.wait(timeout=10)
        for step in range(50):
            log.record(entry(step=step, agent=agent))
            snapshots.append(log.entries())
        return snapshots

    agents = tuple(f"blue_agent_{i}" for i in range(5))
    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(write, agent) for agent in agents]
        snapshots = [future.result(timeout=15) for future in futures]

    final = log.entries()
    assert len(final) == 250
    assert {(item.agent, item.step) for item in final} == {
        (agent, step) for agent in agents for step in range(50)
    }
    for agent in agents:
        assert tuple(item.step for item in final if item.agent == agent) == tuple(range(50))
    for writer_snapshots in snapshots:
        for snapshot in writer_snapshots:
            assert snapshot == final[:len(snapshot)]
def test_recording_cost_grows_linearly_not_quadratically(monkeypatch):
    # One episode has 5 defenders x 500 steps = 2500 entries. Re-checking every stored
    # entry on every record() would cost about n*n/2 entry checks (3 million here).
    calls = {"count": 0}
    original = AuditEntry._check_rep

    def counting(self):
        calls["count"] += 1
        return original(self)

    monkeypatch.setattr(AuditEntry, "_check_rep", counting)
    log = AuditLog()
    n = 400
    for step in range(n):
        log.record(entry(step=step % 50))
    assert calls["count"] <= 10 * n
    calls["count"] = 0
    assert len(log.entries()) == n
    assert calls["count"] >= n          # entries() still audits every stored entry


def test_entries_audits_every_stored_entry_not_only_the_newest():
    log = AuditLog()
    first, second = entry(step=0), entry(step=1)
    log.record(first)
    log.record(second)
    object.__setattr__(first, "reason", "")          # damage the OLDER entry
    log.record(entry(step=2))                         # quick check only looks at the newest
    with pytest.raises(AssertionError):
        log.entries()