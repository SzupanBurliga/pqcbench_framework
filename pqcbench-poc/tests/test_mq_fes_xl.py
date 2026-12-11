"""Testy ataków FES (kod Graya) i XL na MQ nad GF(2); nie wymagają SageMath."""

import numpy as np
import pytest

from pqcbench.attacks import mq_fes, mq_xl
from pqcbench.core import OpCounter, get_attack, get_problem, load_plugins
from pqcbench.problems.mq import evaluate

load_plugins()


def solve(name, params, seed):
    problem = get_problem("mq")
    instance = problem.generate(params, seed)
    ops = OpCounter()
    solution = get_attack(name).run(instance.public(), ops)
    return problem, instance, solution, ops.value


@pytest.mark.parametrize("name", ["mq-fes", "mq-xl"])
@pytest.mark.parametrize("params, seed", [
    ({"n": 8, "mratio": 200}, 1), ({"n": 12, "mratio": 200}, 2), ({"n": 10, "mratio": 100}, 3),
])
def test_attack_solves_instance(name, params, seed):
    problem, instance, solution, ops = solve(name, params, seed)
    assert problem.verify(instance, solution)
    assert ops > 0


def test_fes_with_gray_code_over_high_variables(monkeypatch):
    """Z małą liczbą zmiennych niskich kod Graya faktycznie przebiega wysokie zmienne."""
    monkeypatch.setattr(mq_fes, "LOW_VARS", 4)
    problem, instance, solution, ops = solve("mq-fes", {"n": 14, "mratio": 200}, 5)
    assert problem.verify(instance, solution)
    assert ops % 16 == 0 and ops >= 16


def test_fes_filters_on_64_equations_but_checks_all(monkeypatch):
    """m > 64: filtr po 64 równaniach, wynik sprawdzany na pełnym układzie."""
    problem, instance, solution, _ = solve("mq-fes", {"n": 10, "m": 80}, 6)
    assert problem.verify(instance, solution)


def test_fes_agrees_with_bruteforce_on_solution_set():
    """FES znajduje punkt, który spełnia układ wg niezależnego evaluate()."""
    problem, instance, solution, _ = solve("mq-fes", {"n": 12, "m": 14}, 7)
    d = instance.data
    assert np.array_equal(evaluate(d["Q"], d["L"], solution, 2), d["b"])


@pytest.mark.parametrize("name", ["mq-fes", "mq-xl"])
def test_only_gf2_supported(name):
    instance = get_problem("mq").generate({"n": 6, "q": 3}, 1)
    with pytest.raises(ValueError):
        get_attack(name).run(instance.public(), OpCounter())


def test_xl_returns_none_when_matrix_exceeds_memory_limit(monkeypatch):
    monkeypatch.setattr(mq_xl, "MAX_BYTES", 10)
    problem, instance, solution, _ = solve("mq-xl", {"n": 10, "mratio": 200}, 1)
    assert solution is None


def test_xl_linear_part_and_solver():
    # x0 + x1 = 1, x1 = 1  ->  x = (0, 1)
    system = np.array([[1, 1, 1], [0, 1, 1]], dtype=np.uint8)
    particular, kernel = mq_xl.solve_linear(system, 2)
    assert particular.tolist() == [0, 1] and kernel == []
    assert mq_xl.solve_linear(np.array([[1, 0, 1], [1, 0, 0]], dtype=np.uint8), 2) is None


def test_xl_matrix_row_and_column_counts():
    instance = get_problem("mq").generate({"n": 6, "mratio": 200}, 1)
    d = instance.data
    matrix, ncols = mq_xl.build_matrix(d["Q"], d["L"], d["b"], 3, 6)
    assert ncols == 1 + 6 + 15 + 20                 # jednomiany stopnia <= 3
    assert matrix.shape[0] == 12 * (1 + 6)          # m * (jednomiany stopnia <= 1)
