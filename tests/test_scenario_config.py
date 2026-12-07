"""ScenarioConfig: the seed and the episode length (FR-01).

Partitions: seed (0, normal, negative, bool, float, text) | steps (below, at and above the
minimum of 3, bool, float, text).
"""

import dataclasses

import pytest

from sentinel.runner.scenario_config import ScenarioConfig


def test_defaults_are_the_cc4_evaluation_setup():
    c = ScenarioConfig()
    assert (c.seed, c.steps) == (1234, 500)


def test_last_step_is_one_less_than_the_episode_length():
    assert ScenarioConfig(steps=500).last_step() == 499
    assert ScenarioConfig(steps=3).last_step() == 2


@pytest.mark.parametrize("seed", [0, 1, 1234, 2**31])
def test_accepts_a_non_negative_integer_seed(seed):
    assert ScenarioConfig(seed=seed).seed == seed


@pytest.mark.parametrize("seed", [-1, 1.5, "1234", None, True, False])
def test_rejects_a_bad_seed(seed):
    with pytest.raises(ValueError):
        ScenarioConfig(seed=seed)


@pytest.mark.parametrize("steps", [3, 4, 100, 500])
def test_accepts_an_episode_length_of_at_least_three(steps):
    assert ScenarioConfig(steps=steps).steps == steps


@pytest.mark.parametrize("steps", [2, 0, -1, 500.0, "500", None, True])
def test_rejects_a_bad_episode_length(steps):
    with pytest.raises(ValueError):
        ScenarioConfig(steps=steps)


def test_is_immutable_and_comparable():
    c = ScenarioConfig(seed=7, steps=100)
    with pytest.raises(dataclasses.FrozenInstanceError):
        c.seed = 8
    assert c == ScenarioConfig(seed=7, steps=100)
    assert c != ScenarioConfig(seed=8, steps=100)