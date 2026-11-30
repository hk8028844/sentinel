"""Mission phase of a CC4 episode, worked out from the step number.

CybORG numbers the phases 0, 1, 2 (its source calls them Preplanning, MissionA and
MissionB). The paper calls them phase 1, 2A and 2B. The sizes copy CybORG's
EnterpriseScenarioGenerator._generate_mission_phases.

The phase returned for a step is the phase in force for the action the defender sends
after seeing that step's observation. CybORG's own state variable still shows the
previous phase at that moment, because it is updated at the start of the next step.
"""

from __future__ import annotations


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def phase_sizes(total_steps: int) -> tuple[int, int, int]:
    """Number of steps in each of the three mission phases.

    Requires: total_steps is an integer (not a bool) and total_steps >= 3.
    Ensures: the three sizes add up to total_steps; they are non-increasing; the first
    and the last differ by at most 1.

    Args:
        total_steps: The episode length.

    Returns:
        (size of phase 0, size of phase 1, size of phase 2).

    Raises:
        ValueError: if total_steps is not an integer of at least 3.
    """
    if not _is_int(total_steps) or total_steps < 3:
        raise ValueError("total_steps must be an integer of at least 3")
    quotient, remainder = divmod(total_steps, 3)
    if remainder == 2:
        sizes = (quotient + 1, quotient + 1, quotient)
    elif remainder == 1:
        sizes = (quotient + 1, quotient, quotient)
    else:
        sizes = (quotient, quotient, quotient)
    assert sum(sizes) == total_steps, "phase sizes must cover the whole episode"
    assert sizes[0] >= sizes[1] >= sizes[2] >= 1 and sizes[0] - sizes[2] <= 1
    return sizes


def mission_phase(step: int, total_steps: int = 500) -> int:
    """The mission phase (0, 1 or 2) that a step belongs to.

    Requires: step and total_steps are integers (not bools), total_steps >= 3 and
    0 <= step < total_steps.
    Ensures: the result is 0, 1 or 2, and never decreases as step increases.

    Args:
        step: Environment steps done so far (0 right after reset).
        total_steps: The episode length.

    Returns:
        The phase number.

    Raises:
        ValueError: if total_steps is not an integer of at least 3, or step is not an
            integer in 0..total_steps-1.
    """
    sizes = phase_sizes(total_steps)
    if not _is_int(step) or not 0 <= step < total_steps:
        raise ValueError(f"step must be in 0..{total_steps - 1}")
    if step < sizes[0]:
        phase = 0
    elif step < sizes[0] + sizes[1]:
        phase = 1
    else:
        phase = 2
    assert phase in (0, 1, 2)
    return phase
