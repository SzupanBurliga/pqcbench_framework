import pytest

from pqcbench.core import OpCounter, get_attack, get_problem, load_plugins

load_plugins()


@pytest.fixture(autouse=True)
def no_cache(monkeypatch):
    monkeypatch.setenv("PQCBENCH_CACHE", "")


@pytest.mark.parametrize("name", ["svp-bkz2-20", "svp-bkz2-30"])
def test_bkz2_finds_shortest_vector_on_small_lattice(name):
    problem = get_problem("svp")
    instance = problem.generate({"n": 24}, seed=5)
    ops = OpCounter()
    solution = get_attack(name).run(instance.public(), ops)
    assert problem.verify(instance, solution)
    assert ops.value > 0
    assert problem.quality(instance, solution) == pytest.approx(1.0)
