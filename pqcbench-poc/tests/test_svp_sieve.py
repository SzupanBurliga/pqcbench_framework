import numpy as np
import pytest

from pqcbench.attacks.svp_sieve import KleinSampler, SvpGaussSieve
from pqcbench.core import OpCounter, get_attack, get_problem, load_plugins
from pqcbench.problems.svp import in_lattice

load_plugins()


@pytest.fixture(autouse=True)
def no_cache(monkeypatch):
    monkeypatch.setenv("PQCBENCH_CACHE", "")


def test_gauss_sieve_finds_shortest_vector():
    problem = get_problem("svp")
    instance = problem.generate({"n": 24}, seed=5)
    ops = OpCounter()
    solution = get_attack("svp-gauss-sieve").run(instance.public(), ops)
    assert problem.verify(instance, solution)
    assert problem.quality(instance, solution) == pytest.approx(1.0)
    assert ops.value > 0


def test_klein_sampler_returns_lattice_vectors():
    instance = get_problem("svp").generate({"n": 16}, seed=2)
    B = instance.data["B"]
    sampler = KleinSampler(B, np.random.default_rng(0))
    for _ in range(5):
        v = sampler.sample().astype(np.int64)
        assert in_lattice(v, instance.solution["A"], instance.params["q"])


def test_memory_cap_makes_attack_fail_instead_of_crash(monkeypatch):
    """Przy minimalnym limicie pamięci sito kończy pracę i zwraca wektor z kraty."""
    problem = get_problem("svp")
    instance = problem.generate({"n": 30}, seed=3)
    monkeypatch.setattr(SvpGaussSieve, "max_bytes", 8 * 30 * 20)  # lista na 20 wektorów
    ops = OpCounter()
    solution = get_attack("svp-gauss-sieve").run(instance.public(), ops)
    assert solution is not None and np.any(solution)
    assert in_lattice(solution, instance.solution["A"], instance.params["q"])
    assert not problem.verify(instance, solution)  # za mała lista: nie znalazło lambda_1
