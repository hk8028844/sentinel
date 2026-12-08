"""Evaluation: several policies on several seeds, summarised (FR-15, FR-16, FR-23).

FakeSim has the three methods of BlueFixedActionWrapper. Its reward depends on the seed
(-(seed + 1) per step) and improves by 1 per step when blue_agent_0 sends Remove, so a policy
that removes always beats Sleep by exactly `length` points on every seed.

Partitions
----------
summarise  : one seed | several seeds | duplicate seeds | empty | wrong types
PolicySummary : good | each broken field
EvaluationReport : good | duplicate names | different seeds | empty | wrong types
gain / wins / summary : known and unknown names | ties
format_table / format_actions : with and without a baseline | unknown baseline
Evaluator  : constructor checks | run order | fresh simulator per episode | progress | errors
"""

import dataclasses
import math

import pytest

from sentinel.model.action import Action, ActionType
from sentinel.report.evaluation import (
    EvaluationReport, Evaluator, PolicySummary, summarise,
)
from sentinel.runner.defender import SleepPolicy
from sentinel.runner.episode_runner import EpisodeResult

NAMES = [f"blue_agent_{i}" for i in range(5)]
H0 = "restricted_zone_a_subnet_server_host_0"
LABELS = [f"Analyse {H0}", f"Remove {H0}", "Monitor", "Sleep"]
REMOVE_INDEX = 1
BITS = [[False] * 8 for _ in range(4)]
LENGTH = 4


class FakeSim:
    def __init__(self, seed, length=LENGTH):
        self.seed, self.length, self.t = seed, length, 0

    def reset(self):
        self.t = 0
        return ({n: {"success": "UNKNOWN"} for n in NAMES}, {n: {} for n in NAMES})

    def action_labels(self, agent):
        return list(LABELS)

    def step(self, actions):
        self.t += 1
        reward = -(self.seed + 1) + (1 if actions["blue_agent_0"] == REMOVE_INDEX else 0)
        over = self.t >= self.length
        raw = {n: {"action": "Sleep", "message": BITS, "success": "TRUE"} for n in NAMES}
        return (raw, {n: reward for n in NAMES}, {n: False for n in NAMES},
                {n: over for n in NAMES}, {n: {} for n in NAMES})


def make_env(config):
    return FakeSim(config.seed)


class Remover:
    def decide(self, observation):
        if observation.agent == "blue_agent_0":
            return Action(ActionType.REMOVE, H0)
        return Action(ActionType.SLEEP)


POLICIES = {
    "sleep": lambda agent, catalog: SleepPolicy(),
    "remover": lambda agent, catalog: Remover(),
}


def evaluator(**overrides):
    args = dict(make_env=make_env, policies=POLICIES, seeds=[0, 1, 2], steps=500)
    args.update(overrides)
    return Evaluator(**args)


def result(seed=0, total=-4.0, sent=(("SLEEP", 20),), replaced=0, skipped=0, steps=4):
    history = (total / steps,) * steps
    return EpisodeResult(seed=seed, steps=steps, team_total=total, team_history=history,
                         sent=sent, replaced=replaced, skipped=skipped)


# ---- summarise --------------------------------------------------------------------------------

def test_summary_of_one_episode_has_zero_spread():
    s = summarise("sleep", [result(seed=7, total=-10.0)])
    assert (s.name, s.seeds, s.totals) == ("sleep", (7,), (-10.0,))
    assert s.mean == -10.0 and s.stdev == 0.0 and s.best == -10.0 and s.worst == -10.0


def test_summary_of_several_episodes():
    s = summarise("p", [result(1, -10.0), result(2, -20.0), result(3, -30.0)])
    assert s.seeds == (1, 2, 3) and s.totals == (-10.0, -20.0, -30.0)
    assert s.mean == -20.0
    assert s.stdev == pytest.approx(10.0)             # sample standard deviation
    assert s.best == -10.0 and s.worst == -30.0


def test_summary_averages_replaced_skipped_and_actions_per_episode():
    a = result(1, sent=(("RESTORE", 2), ("SLEEP", 18)), replaced=2, skipped=4)
    b = result(2, sent=(("SLEEP", 20),), replaced=0, skipped=2)
    s = summarise("p", [a, b])
    assert s.mean_replaced == 1.0 and s.mean_skipped == 3.0
    assert s.mean_sent == (("RESTORE", 1.0), ("SLEEP", 19.0))


def test_summary_keeps_the_order_of_the_results():
    s = summarise("p", [result(5, -1.0), result(2, -3.0)])
    assert s.seeds == (5, 2) and s.totals == (-1.0, -3.0)


@pytest.mark.parametrize("bad", [[], (), None, "results", 5])
def test_summarise_rejects_a_bad_results_collection(bad):
    with pytest.raises(ValueError):
        summarise("p", bad)


def test_summarise_rejects_things_that_are_not_results():
    with pytest.raises(ValueError):
        summarise("p", [result(1), "x"])


def test_summarise_rejects_repeated_seeds():
    with pytest.raises(ValueError):
        summarise("p", [result(1), result(1, -9.0)])


@pytest.mark.parametrize("name", ["", "  ", None, 5])
def test_summarise_rejects_a_bad_name(name):
    with pytest.raises(ValueError):
        summarise(name, [result(1)])


# ---- PolicySummary ----------------------------------------------------------------------------

def good(**changes):
    fields = dict(name="p", seeds=(1, 2), totals=(-10.0, -20.0), mean=-15.0,
                  stdev=math.sqrt(50.0), best=-10.0, worst=-20.0, mean_replaced=0.0,
                  mean_skipped=1.5, mean_sent=(("SLEEP", 19.0),))
    fields.update(changes)
    return PolicySummary(**fields)


def test_a_good_summary_is_accepted_and_immutable():
    s = good()
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.mean = 0.0


@pytest.mark.parametrize("changes", [
    {"name": ""}, {"name": None},
    {"seeds": []}, {"seeds": ()}, {"seeds": (1, 1), "totals": (-1.0, -2.0)}, {"seeds": (-1, 2)}, {"seeds": (True, 2)},
    {"totals": (-10.0,)}, {"totals": [-10.0, -20.0]}, {"totals": (-10, -20.0)}, {"totals": (-10.0, math.nan)},
    {"mean": -14.0}, {"mean": -15}, {"mean": math.inf},
    {"stdev": 1.0}, {"stdev": -math.sqrt(50.0)},
    {"best": -20.0}, {"worst": -10.0},
    {"mean_replaced": -1.0}, {"mean_skipped": -0.5}, {"mean_skipped": 1},
    {"mean_sent": [("SLEEP", 19.0)]}, {"mean_sent": (("SLEEP", 0.0),)}, {"mean_sent": (("SLEEP", 19),)},
    {"mean_sent": (("SLEEP", 1.0), ("SLEEP", 2.0))}, {"mean_sent": (("SLEEP", 1.0), ("REMOVE", 2.0))},
    {"mean_sent": ((1, 2.0),)},
])
def test_a_summary_with_a_broken_field_is_rejected(changes):
    with pytest.raises(ValueError):
        good(**changes)


# ---- EvaluationReport -------------------------------------------------------------------------

def two_policies():
    sleep = summarise("sleep", [result(1, -100.0), result(2, -200.0)])
    rules = summarise("rules", [result(1, -10.0), result(2, -250.0)])
    return EvaluationReport((sleep, rules))


def test_report_lists_names_in_order_and_finds_summaries():
    r = two_policies()
    assert r.names() == ("sleep", "rules")
    assert r.summary("rules").mean == -130.0


def test_gain_is_the_difference_of_the_means():
    assert two_policies().gain("rules", "sleep") == pytest.approx(20.0)     # -130 - (-150)
    assert two_policies().gain("sleep", "sleep") == 0.0


def test_wins_counts_seeds_where_the_policy_was_strictly_better():
    r = two_policies()
    assert r.wins("rules", "sleep") == 1          # seed 1 better, seed 2 worse
    assert r.wins("sleep", "rules") == 1
    assert r.wins("sleep", "sleep") == 0          # a tie is not a win


@pytest.mark.parametrize("bad", ["nobody", "", None])
def test_unknown_names_are_rejected(bad):
    r = two_policies()
    with pytest.raises(ValueError):
        r.summary(bad)
    with pytest.raises(ValueError):
        r.gain(bad, "sleep")
    with pytest.raises(ValueError):
        r.wins("sleep", bad)


@pytest.mark.parametrize("bad", [(), [], None, "x"])
def test_report_rejects_a_bad_summaries_collection(bad):
    with pytest.raises(ValueError):
        EvaluationReport(bad)


def test_report_rejects_things_that_are_not_summaries():
    with pytest.raises(ValueError):
        EvaluationReport((two_policies().summaries[0], "x"))


def test_report_rejects_repeated_names():
    s = summarise("sleep", [result(1)])
    with pytest.raises(ValueError):
        EvaluationReport((s, s))


def test_report_rejects_policies_played_on_different_seeds():
    with pytest.raises(ValueError):
        EvaluationReport((summarise("a", [result(1)]), summarise("b", [result(2)])))


def test_report_is_immutable():
    with pytest.raises(dataclasses.FrozenInstanceError):
        two_policies().summaries = ()


# ---- text output ------------------------------------------------------------------------------

def test_table_without_a_baseline_has_a_row_per_policy_and_no_comparison():
    text = two_policies().format_table()
    lines = text.splitlines()
    assert lines[0] == "Team total over 2 seeds: 1, 2"
    assert "mean" in lines[1] and "gain" not in lines[1]
    assert lines[2].startswith("sleep") and "-150.0" in lines[2]
    assert lines[3].startswith("rules") and "-130.0" in lines[3]
    assert len(lines) == 4


def test_table_with_a_baseline_shows_gain_and_wins():
    lines = two_policies().format_table("sleep").splitlines()
    assert "gain" in lines[1] and "wins" in lines[1]
    assert lines[2].rstrip().endswith("-")                # the baseline has nothing to compare
    assert "+20.0" in lines[3] and lines[3].rstrip().endswith("1/2")


def test_table_rejects_an_unknown_baseline():
    with pytest.raises(ValueError):
        two_policies().format_table("nobody")


def test_actions_text_lists_each_policy():
    a = summarise("sleep", [result(1, sent=(("SLEEP", 20),))])
    b = summarise("rules", [result(1, sent=(("REMOVE", 3), ("SLEEP", 17)))])
    lines = EvaluationReport((a, b)).format_actions().splitlines()
    assert lines[1] == "  sleep: SLEEP 20.0"
    assert lines[2] == "  rules: REMOVE 3.0, SLEEP 17.0"


# ---- Evaluator: constructor -------------------------------------------------------------------

@pytest.mark.parametrize("overrides", [
    {"make_env": None}, {"make_env": "env"},
    {"policies": {}}, {"policies": None}, {"policies": [("a", lambda a, c: None)]},
    {"policies": {"": lambda a, c: None}}, {"policies": {"a": "not callable"}}, {"policies": {5: lambda a, c: None}},
    {"seeds": []}, {"seeds": None}, {"seeds": [1, 1]}, {"seeds": [-1]}, {"seeds": [True]}, {"seeds": "123"},
    {"steps": 2}, {"steps": 500.0}, {"steps": True},
    {"progress": "log"},
])
def test_constructor_rejects_bad_arguments(overrides):
    with pytest.raises(ValueError):
        evaluator(**overrides)


def test_constructor_plays_nothing():
    calls = []
    evaluator(make_env=lambda c: calls.append(c) or FakeSim(c.seed))
    assert calls == []


# ---- Evaluator: running -----------------------------------------------------------------------

def test_run_plays_every_policy_on_every_seed():
    report = evaluator().run()
    assert report.names() == ("sleep", "remover")
    for name in report.names():
        assert report.summary(name).seeds == (0, 1, 2)


def test_scores_come_from_the_runner_and_count_the_team_reward_once():
    report = evaluator().run()
    # sleep: -(seed + 1) per step for 4 steps -> -4, -8, -12
    assert report.summary("sleep").totals == (-4.0, -8.0, -12.0)
    assert report.summary("sleep").mean == -8.0
    # remover: one point better per step
    assert report.summary("remover").totals == (0.0, -4.0, -8.0)


def test_comparison_numbers():
    report = evaluator().run()
    assert report.gain("remover", "sleep") == pytest.approx(4.0)
    assert report.wins("remover", "sleep") == 3
    assert report.wins("sleep", "remover") == 0


def test_action_counts_are_summarised():
    s = evaluator().run().summary("remover")
    assert dict(s.mean_sent) == {"REMOVE": 4.0, "SLEEP": 16.0}


def test_a_new_simulator_is_built_for_every_episode_with_the_right_config():
    configs = []

    def spy(config):
        configs.append((config.seed, config.steps))
        return FakeSim(config.seed)

    evaluator(make_env=spy, seeds=[5, 6], steps=7).run()
    assert configs == [(5, 7), (6, 7), (5, 7), (6, 7)]         # sleep: 5, 6 then remover: 5, 6


def test_progress_is_told_about_every_episode_in_order():
    seen = []
    evaluator(progress=lambda name, seed, res: seen.append((name, seed, res.team_total))).run()
    assert seen == [("sleep", 0, -4.0), ("sleep", 1, -8.0), ("sleep", 2, -12.0),
                    ("remover", 0, 0.0), ("remover", 1, -4.0), ("remover", 2, -8.0)]


def test_the_order_of_seeds_does_not_change_any_score():
    a = evaluator(seeds=[0, 1, 2]).run().summary("sleep")
    b = evaluator(seeds=[2, 0, 1]).run().summary("sleep")
    assert dict(zip(a.seeds, a.totals)) == dict(zip(b.seeds, b.totals))
    assert a.mean == b.mean


def test_the_constructor_copies_the_policies_and_seeds_it_is_given():
    policies, seeds = dict(POLICIES), [0, 1]
    e = evaluator(policies=policies, seeds=seeds)
    policies.clear()
    seeds.append(9)
    report = e.run()
    assert report.names() == ("sleep", "remover") and report.summary("sleep").seeds == (0, 1)


def test_running_twice_gives_equal_reports():
    e = evaluator()
    assert e.run() == e.run()


def test_two_evaluators_with_equal_arguments_agree():
    assert evaluator().run() == evaluator().run()


def test_an_error_inside_an_episode_is_not_hidden():
    def broken(agent, catalog):
        class Bad:
            def decide(self, observation):
                return "Sleep"
        return Bad()

    with pytest.raises(ValueError):
        evaluator(policies={"bad": broken}).run()


def test_the_evaluator_exposes_only_run():
    assert {n for n in dir(evaluator()) if not n.startswith("_")} == {"run"}


def test_a_broken_rep_is_noticed_by_run():
    e = evaluator()
    e._seeds = ()
    with pytest.raises(AssertionError):
        e.run()


def test_a_sound_evaluator_passes_check_rep():
    assert evaluator()._check_rep() is True