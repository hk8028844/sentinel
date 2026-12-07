"""FR-15: the ScoreKeeper adds up per-step rewards and reports one team total.

In CC4 all five defenders receive the same reward at every step, so the team total is that
one value. It must not be the sum of five (that would count the same penalty five times).

Partitions
----------
constructor : valid names | empty list | duplicate | empty or non-text name | a bare string
add         : valid step | missing defender | extra defender | rewards that differ
              | bad reward values (bool, text, None, nan, inf)
state       : a rejected add changes nothing | totals stay exact over a whole episode
"""

import math
from fractions import Fraction

import pytest

from sentinel.runner.score_keeper import ScoreKeeper

AGENTS = [f"blue_agent_{i}" for i in range(5)]


def same(value, agents=AGENTS):
    """One step's rewards: every defender gets the same value."""
    return {a: value for a in agents}


@pytest.fixture
def keeper():
    return ScoreKeeper(AGENTS)


# ---- constructor ------------------------------------------------------------------------------

def test_a_new_keeper_has_no_score_and_no_steps(keeper):
    assert keeper.steps() == 0
    assert keeper.team_total() == 0
    assert keeper.team_history() == ()
    assert all(keeper.total(a) == 0 for a in AGENTS)


def test_keeper_remembers_its_defenders_in_order(keeper):
    assert keeper.agents() == tuple(AGENTS)


def test_a_single_defender_is_allowed():
    assert ScoreKeeper(["blue_agent_0"]).agents() == ("blue_agent_0",)


@pytest.mark.parametrize("bad", [[], (), ["a", "a"], ["a", ""], ["a", " "], ["a", None], ["a", 5], "abc", None, 5])
def test_rejects_a_bad_defender_list(bad):
    with pytest.raises(ValueError):
        ScoreKeeper(bad)


# ---- add: the normal case ---------------------------------------------------------------------

def test_one_step_updates_every_total_and_the_team_total_once(keeper):
    keeper.add(same(-3))
    assert keeper.team_total() == -3          # not -15
    assert all(keeper.total(a) == -3 for a in AGENTS)
    assert keeper.steps() == 1
    assert keeper.team_history() == (-3,)


def test_totals_add_up_over_several_steps(keeper):
    for value in (0, -1, -10, -1, 0):
        keeper.add(same(value))
    assert keeper.team_total() == -12
    assert keeper.total("blue_agent_3") == -12
    assert keeper.steps() == 5
    assert keeper.team_history() == (0, -1, -10, -1, 0)


def test_totals_stay_exact_over_a_whole_episode(keeper):
    for _ in range(499):
        keeper.add(same(-1.0))
    assert keeper.team_total() == -499
    assert keeper.steps() == 499


def test_accepts_ints_floats_and_other_real_numbers(keeper):
    keeper.add(same(-1))
    keeper.add(same(-0.5))
    keeper.add(same(Fraction(-1, 4)))
    assert keeper.team_total() == pytest.approx(-1.75)


def test_dictionary_order_does_not_matter(keeper):
    keeper.add({a: -2 for a in reversed(AGENTS)})
    assert keeper.team_total() == -2


def test_positive_and_zero_rewards_are_allowed(keeper):
    keeper.add(same(2))
    keeper.add(same(0))
    assert keeper.team_total() == 2


# ---- add: rejected input ----------------------------------------------------------------------

def test_rejects_a_missing_defender(keeper):
    with pytest.raises(ValueError):
        keeper.add(same(-1, AGENTS[:4]))


def test_rejects_an_unknown_defender(keeper):
    rewards = same(-1)
    rewards["blue_agent_9"] = -1
    with pytest.raises(ValueError):
        keeper.add(rewards)


def test_rejects_rewards_that_differ_between_defenders(keeper):
    rewards = same(-1)
    rewards["blue_agent_2"] = -2
    with pytest.raises(ValueError):
        keeper.add(rewards)


def test_tiny_float_noise_between_defenders_is_tolerated(keeper):
    rewards = same(-1.0)
    rewards["blue_agent_4"] = -1.0 - 1e-12
    keeper.add(rewards)
    assert keeper.team_total() == pytest.approx(-1.0)


@pytest.mark.parametrize("bad", [True, False, "1", None, [1], math.nan, math.inf, -math.inf])
def test_rejects_a_bad_reward_value(keeper, bad):
    with pytest.raises(ValueError):
        keeper.add(same(bad))


@pytest.mark.parametrize("bad", [None, [], "rewards", 5, [("blue_agent_0", 1)]])
def test_rejects_rewards_that_are_not_a_mapping(keeper, bad):
    with pytest.raises(ValueError):
        keeper.add(bad)


def test_a_rejected_add_changes_nothing(keeper):
    keeper.add(same(-4))
    for bad in (same(-1, AGENTS[:2]), {**same(-1), "blue_agent_1": -9}, same(math.nan), same(True)):
        with pytest.raises(ValueError):
            keeper.add(bad)
    assert keeper.steps() == 1
    assert keeper.team_total() == -4
    assert keeper.team_history() == (-4,)
    assert all(keeper.total(a) == -4 for a in AGENTS)


# ---- total(agent) -----------------------------------------------------------------------------

@pytest.mark.parametrize("bad", ["blue_agent_9", "", None, 0])
def test_total_rejects_an_unknown_defender(keeper, bad):
    with pytest.raises(ValueError):
        keeper.total(bad)


# ---- exposure ---------------------------------------------------------------------------------

def test_keeper_copies_the_defender_list_it_is_given():
    names = list(AGENTS)
    keeper = ScoreKeeper(names)
    names.clear()
    names.append("intruder")
    assert keeper.agents() == tuple(AGENTS)
    keeper.add(same(-1))
    assert keeper.team_total() == -1


def test_add_does_not_keep_or_change_the_callers_dictionary(keeper):
    rewards = same(-2)
    keeper.add(rewards)
    assert rewards == same(-2)
    rewards["blue_agent_0"] = 100
    rewards.clear()
    assert keeper.team_total() == -2 and keeper.total("blue_agent_0") == -2


def test_history_and_agents_are_immutable_tuples(keeper):
    keeper.add(same(-1))
    history = keeper.team_history()
    assert isinstance(history, tuple) and isinstance(keeper.agents(), tuple)
    with pytest.raises(TypeError):
        history[0] = 5
    keeper.add(same(-1))
    assert history == (-1,)                  # an older snapshot does not change
    assert keeper.team_history() == (-1, -1)


def test_keeper_exposes_only_its_methods(keeper):
    public = {n for n in dir(keeper) if not n.startswith("_")}
    assert public == {"add", "agents", "steps", "team_history", "team_total", "total"}


# ---- repeatability ----------------------------------------------------------------------------

def test_two_keepers_fed_the_same_rewards_agree():
    a, b = ScoreKeeper(AGENTS), ScoreKeeper(AGENTS)
    for value in (0, -1, -7, 0, -2):
        a.add(same(value))
        b.add(same(value))
    assert a.team_total() == b.team_total()
    assert a.team_history() == b.team_history()
    assert [a.total(x) for x in AGENTS] == [b.total(x) for x in AGENTS]


# ---- checkRep (whitebox): breaking the rep from inside is noticed -----------------------------

CALLS = [
    ("add", lambda k: k.add(same(-1))),
    ("total", lambda k: k.total("blue_agent_0")),
    ("team_total", lambda k: k.team_total()),
    ("steps", lambda k: k.steps()),
    ("team_history", lambda k: k.team_history()),
    ("agents", lambda k: k.agents()),
]
BREAKS = [
    ("a total drifts from the team total", lambda k: k._totals.__setitem__("blue_agent_1", 99.0)),
    ("a defender disappears", lambda k: k._totals.pop("blue_agent_2")),
    ("history and step count disagree", lambda k: k._history.append(-1.0)),
    ("team total is not the sum of the history", lambda k: setattr(k, "_team", 5.0)),
]


def test_a_sound_keeper_passes_check_rep(keeper):
    keeper.add(same(-2))
    assert keeper._check_rep() is True


@pytest.mark.parametrize("break_name,breaker", BREAKS, ids=[b[0] for b in BREAKS])
@pytest.mark.parametrize("call_name,call", CALLS, ids=[c[0] for c in CALLS])
def test_every_public_method_notices_a_broken_rep(call_name, call, break_name, breaker):
    keeper = ScoreKeeper(AGENTS)
    keeper.add(same(-1))
    breaker(keeper)
    with pytest.raises(AssertionError):
        call(keeper)