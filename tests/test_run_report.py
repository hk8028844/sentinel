"""Checks the scores, action counts and fallback counts required by FR-23."""

from dataclasses import FrozenInstanceError

import pytest

from sentinel.model.action import Action, ActionType
from sentinel.report.audit_log import AuditEntry
from sentinel.report.run_report import RunReport
from sentinel.runner.episode_runner import EpisodeResult


SLEEP = Action(ActionType.SLEEP)
ANALYSE = Action(ActionType.ANALYSE, "server")
REMOVE = Action(ActionType.REMOVE, "server")


@pytest.fixture
def episode():
    result = EpisodeResult(77, 2, -2.5, (-2.0, -0.5), (("ANALYSE", 1), ("SLEEP", 3)), 1, 1)
    entries = (
        AuditEntry(0, "blue_agent_1", REMOVE, "unusable", replaced=True),
        AuditEntry(0, "blue_agent_0", ANALYSE, "policy"),
        AuditEntry(1, "blue_agent_1", SLEEP, "policy"),
        AuditEntry(1, "blue_agent_0", SLEEP, "busy", skipped=True),
    )
    return result, entries


def test_format_includes_the_score_and_run_length(episode):
    report = RunReport(*episode).format()
    assert "Seed: 77" in report
    assert "Steps played: 2" in report
    assert "Team score: -2.5" in report


def test_counts_actual_actions_and_keeps_busy_and_invalid_counts_distinct(episode):
    report = RunReport(*episode).format()
    assert "Invalid actions replaced: 1" in report
    assert "Busy decisions skipped: 1" in report
    assert "Actions sent: ANALYSE=1, SLEEP=3" in report
    assert "blue_agent_0: ANALYSE=1, SLEEP=1 (replaced=0, skipped=1)" in report
    assert "blue_agent_1: SLEEP=2 (replaced=1, skipped=0)" in report
    assert "REMOVE" not in report


def test_format_does_not_depend_on_log_order(episode):
    result, entries = episode
    assert RunReport(result, entries).format() == RunReport(result, entries[::-1]).format()


def test_zero_step_episode_formats_without_defender_rows():
    report = RunReport(EpisodeResult(0, 0, 0.0, (), (), 0, 0), ()).format()
    assert "Steps played: 0" in report
    assert "Actions sent: none" in report
    assert "No defender decisions recorded." in report


def test_report_is_immutable(episode):
    report = RunReport(*episode)
    with pytest.raises(FrozenInstanceError):
        report.entries = ()


@pytest.mark.parametrize("invalid_entries", [[], (None,)])
def test_rejects_invalid_entry_storage(episode, invalid_entries):
    result, _ = episode
    with pytest.raises(ValueError, match="entries"):
        RunReport(result, invalid_entries)


def test_rejects_an_incomplete_snapshot(episode):
    result, entries = episode
    with pytest.raises(ValueError, match="match the episode result"):
        RunReport(result, entries[:-1])
