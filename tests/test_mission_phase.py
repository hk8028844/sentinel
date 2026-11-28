import pytest
from sentinel.model.mission_phase import mission_phase, phase_sizes


@pytest.mark.parametrize("total,sizes", [(500, (167, 167, 166)), (501, (167, 167, 167)), (100, (34, 33, 33)), (101, (34, 34, 33)), (3, (1, 1, 1))])
def test_phase_sizes_match_cyborg(total, sizes):
    assert phase_sizes(total) == sizes


@pytest.mark.parametrize("step,phase", [(0, 0), (166, 0), (167, 1), (333, 1), (334, 2), (499, 2)])
def test_boundaries_for_500_steps(step, phase):
    assert mission_phase(step, 500) == phase


@pytest.mark.parametrize("step,phase", [(33, 0), (34, 1), (66, 1), (67, 2), (99, 2)])
def test_boundaries_for_100_steps(step, phase):
    assert mission_phase(step, 100) == phase


@pytest.mark.parametrize("step,phase", [(33, 0), (34, 1), (67, 1), (68, 2), (100, 2)])
def test_boundaries_for_101_steps(step, phase):
    assert mission_phase(step, 101) == phase


def test_default_is_500_steps():
    assert mission_phase(167) == 1


@pytest.mark.parametrize("step", [-1, 500, 1000])
def test_rejects_a_step_outside_the_episode(step):
    with pytest.raises(ValueError):
        mission_phase(step, 500)


@pytest.mark.parametrize("total", [0, 1, 2, -5])
def test_rejects_too_few_total_steps(total):
    with pytest.raises(ValueError):
        phase_sizes(total)
    with pytest.raises(ValueError):
        mission_phase(0, total)