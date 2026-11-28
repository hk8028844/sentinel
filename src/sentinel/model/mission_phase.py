"""Mission phase of a CC4 episode, worked out from the step number.

CybORG numbers the phases 0, 1, 2 (its source calls them Preplanning, MissionA and
MissionB). The paper calls them phase 1, 2A and 2B. The sizes copy CybORG's
EnterpriseScenarioGenerator._generate_mission_phases.
"""

from __future__ import annotations


def phase_sizes(total_steps: int) -> tuple[int, int, int]:
    """Number of steps in each of the three mission phases."""
    if not isinstance(total_steps, int) or total_steps < 3:
        raise ValueError("total_steps must be an integer of at least 3")
    quotient, remainder = divmod(total_steps, 3)
    if remainder == 2:
        return (quotient + 1, quotient + 1, quotient)
    if remainder == 1:
        return (quotient + 1, quotient, quotient)
    return (quotient, quotient, quotient)


def mission_phase(step: int, total_steps: int = 500) -> int:
    """The mission phase (0, 1 or 2) that a step belongs to.

    Pre: 0 <= step < total_steps and total_steps >= 3. Raises ValueError otherwise.
    """
    sizes = phase_sizes(total_steps)
    if not isinstance(step, int) or not 0 <= step < total_steps:
        raise ValueError(f"step must be in 0..{total_steps - 1}")
    if step < sizes[0]:
        return 0
    if step < sizes[0] + sizes[1]:
        return 1
    return 2