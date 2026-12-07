"""Builds the real CC4 simulator. CybORG is imported inside the function, so the rest of
Sentinel (and its tests) work in an environment where CybORG is not installed."""

from __future__ import annotations

from typing import Any

from sentinel.runner.scenario_config import ScenarioConfig


def make_wrapper(config: ScenarioConfig) -> Any:
    """Creates the CC4 enterprise scenario wrapped in BlueFixedActionWrapper.

    The red and green agent classes are passed explicitly. Their defaults are None, and
    with None nothing happens in the simulation (no attacks, no normal users), which gives
    a reward of exactly 0 for everyone. The blue agent class is SleepAgent, but the
    wrapper replaces it: the actions we send are the ones that run.

    Requires: CybORG is importable (run this from the CybORG virtual environment) and
    config is a ScenarioConfig.
    Ensures: the result has reset(), step() and action_labels(), and is ready for reset().

    Args:
        config: The seed and the episode length.

    Returns:
        A BlueFixedActionWrapper around a seeded CybORG environment.

    Raises:
        ValueError: if config is not a ScenarioConfig.
        ImportError: if CybORG is not installed in the running environment.
    """
    if not isinstance(config, ScenarioConfig):
        raise ValueError("config must be a ScenarioConfig")
    from CybORG import CybORG
    from CybORG.Agents import EnterpriseGreenAgent, FiniteStateRedAgent, SleepAgent
    from CybORG.Agents.Wrappers import BlueFixedActionWrapper
    from CybORG.Simulator.Scenarios import EnterpriseScenarioGenerator

    generator = EnterpriseScenarioGenerator(
        blue_agent_class=SleepAgent,
        green_agent_class=EnterpriseGreenAgent,
        red_agent_class=FiniteStateRedAgent,
        steps=config.steps,
    )
    return BlueFixedActionWrapper(env=CybORG(scenario_generator=generator, seed=config.seed))