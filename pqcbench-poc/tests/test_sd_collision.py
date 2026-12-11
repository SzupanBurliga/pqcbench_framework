"""Testy ataków Sterna i Dumera na SD (czysty numpy, bez SageMath)."""

import numpy as np
import pytest

from pqcbench.attacks.sd_collision import matches, pack_words, row_reduce, subsets
from pqcbench.core import OpCounter, get_attack, get_problem, load_plugins

load_plugins()
NEW = ["sd-stern-p1", "sd-stern-p2", "sd-dumer-p1", "sd-dumer-p2"]


@pytest.mark.parametrize("name", NEW)
@pytest.mark.parametrize("n, seed", [(24, 1), (40, 2), (60, 3)])
def test_attack_finds_valid_error_vector(name, n, seed):
    problem = get_problem("sd")
    instance = problem.generate({"n": n}, seed)
    ops = OpCounter()
    solution = get_attack(name).run(instance.public(), ops)
    assert problem.verify(instance, solution)
    assert ops.value >= 1


@pytest.mark.parametrize("name", NEW)
def test_small_weight_is_handled(name):
    """t = 1 < 2p: atak obniża p zamiast kręcić się w nieskończoność."""
    problem = get_problem("sd")
    instance = problem.generate({"n": 20, "t": 1}, seed=4)
    solution = get_attack(name).run(instance.public(), OpCounter())
    assert problem.verify(instance, solution)


def test_row_reduce_makes_identity_on_pivot_columns():
    rng = np.random.default_rng(0)
    M = rng.integers(0, 2, size=(8, 21), dtype=np.uint8)
    original = M.copy()
    assert row_reduce(M, 8)
    assert np.array_equal(M[:, :8], np.eye(8, dtype=np.uint8))
    # operacje wierszowe nie zmieniają zbioru rozwiązań: rząd się zgadza
    from pqcbench.problems.sd import rank_gf2
    assert rank_gf2(M) == rank_gf2(original)


def test_row_reduce_detects_singular():
    M = np.array([[1, 1, 0, 1], [1, 1, 1, 0]], dtype=np.uint8)
    assert not row_reduce(M, 2)


def test_matches_returns_all_equal_pairs():
    left = np.array([5, 3, 5, 9], dtype=np.uint64)
    right = np.array([5, 7, 3], dtype=np.uint64)
    i, j = matches(left, right)
    assert sorted(zip(i.tolist(), j.tolist())) == [(0, 0), (1, 2), (2, 0)]


def test_pack_words_and_subsets():
    bits = np.array([[1, 0], [1, 1]], dtype=np.uint8)
    assert pack_words(bits).tolist() == [3, 2]
    assert subsets(4, 2).shape == (6, 2)
    assert subsets(4, 0).shape == (1, 0)


def test_iteration_count_decreases_with_larger_p():
    """Kolizje na p = 2 potrzebują średnio mniej iteracji niż na p = 1."""
    problem = get_problem("sd")
    totals = {}
    for name in ("sd-stern-p1", "sd-stern-p2"):
        total = 0
        for seed in range(6):
            instance = problem.generate({"n": 80}, seed)
            ops = OpCounter()
            get_attack(name).run(instance.public(), ops)
            total += ops.value
        totals[name] = total
    assert totals["sd-stern-p2"] < totals["sd-stern-p1"]
