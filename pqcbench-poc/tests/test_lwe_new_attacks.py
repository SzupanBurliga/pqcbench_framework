"""Testy nowych ataków na LWE: BDD (Babai) i atak pierwotny z BKZ 2.0."""

import numpy as np
import pytest

from pqcbench.attacks.lwe_bdd import independent_rows, invert_mod, qary_lattice
from pqcbench.core import OpCounter, get_attack, get_problem, load_plugins

load_plugins()


def solve(name, n, seed=11, **params):
    problem = get_problem("lwe")
    instance = problem.generate({"n": n, **params}, seed=seed)
    ops = OpCounter()
    solution = get_attack(name).run(instance.public(), ops)
    return problem, instance, solution, ops.value


@pytest.mark.parametrize("name, n", [
    ("lwe-bdd-lll", 12), ("lwe-bdd-bkz20", 16),
    ("lwe-primal-bkz2-20", 16), ("lwe-primal-bkz2-30", 16),
])
def test_attack_recovers_secret(name, n):
    problem, instance, solution, ops = solve(name, n)
    assert problem.verify(instance, solution)
    assert ops > 0


def test_bdd_rows_independent_and_inverse_correct():
    instance = get_problem("lwe").generate({"n": 15}, seed=3)
    A, q = instance.data["A"], instance.params["q"]
    rows = independent_rows(A, q)
    assert len(rows) == 15
    inverse = invert_mod(A[rows], q)
    assert np.array_equal(A[rows] @ inverse % q, np.eye(15, dtype=np.int64))


def test_bdd_lattice_contains_a_times_s():
    """Wektor A*s mod q (w kolejności first + rest) należy do kraty q-arnej."""
    instance = get_problem("lwe").generate({"n": 10}, seed=4)
    A, q = instance.data["A"], instance.params["q"]
    basis, first, rest = qary_lattice(A, q)
    x = (A @ instance.solution) % q
    x = np.concatenate([x[first], x[rest]])
    n = A.shape[1]
    # x2 = C*x1 (mod q): współrzędne x1 to współczynniki przy pierwszych n wierszach bazy
    combo = np.zeros(A.shape[0], dtype=np.int64)
    for i in range(n):
        combo += int(x[i]) * np.array([basis[i, j] for j in range(A.shape[0])])
    assert np.all((combo[n:] - x[n:]) % q == 0)


def test_bdd_returns_none_or_valid_never_garbage():
    """Na zbyt trudnej instancji BDD zwraca None albo poprawny sekret."""
    problem, instance, solution, _ = solve("lwe-bdd-lll", 60, seed=1)
    assert solution is None or problem.verify(instance, solution)


def test_bkz2_counts_enumeration_nodes():
    _, _, _, ops = solve("lwe-primal-bkz2-20", 20)
    assert ops > 1000
