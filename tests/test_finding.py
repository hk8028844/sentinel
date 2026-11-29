import pytest
from dataclasses import FrozenInstanceError
from sentinel.model.finding import FileFinding


def make(**overrides):
    fields = dict(step=51, host="restricted_zone_a_subnet_user_host_3", name="escalate.sh", path="/tmp/", density=0.9)
    fields.update(overrides)
    return FileFinding(**fields)


def test_keeps_its_fields():
    f = make()
    assert (f.step, f.name, f.path, f.density) == (51, "escalate.sh", "/tmp/", 0.9)


def test_is_immutable():
    with pytest.raises(FrozenInstanceError):
        make().name = "x"


@pytest.mark.parametrize("density", [0, 0.0, 1, 1.0, 0.5])
def test_accepts_density_from_0_to_1(density):
    assert make(density=density).density == density


@pytest.mark.parametrize("bad", [-0.1, 1.1, "0.9", None, True])
def test_rejects_bad_density(bad):
    with pytest.raises(ValueError):
        make(density=bad)


@pytest.mark.parametrize("bad", [-1, 1.5, "1", True])
def test_rejects_bad_step(bad):
    with pytest.raises(ValueError):
        make(step=bad)


@pytest.mark.parametrize("field", ["host", "name"])
@pytest.mark.parametrize("bad", ["", None, 5])
def test_rejects_bad_host_or_name(field, bad):
    with pytest.raises(ValueError):
        make(**{field: bad})


def test_rejects_a_path_that_is_not_a_string():
    with pytest.raises(ValueError):
        make(path=None)