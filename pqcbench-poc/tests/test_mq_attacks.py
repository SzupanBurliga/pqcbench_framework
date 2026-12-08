import math

import numpy as np
import pytest

from pqcbench.core import ATTACKS, OpCounter, get_attack, get_problem, load_plugins
from pqcbench.attacks.mq_bruteforce import evaluate_block
from pqcbench.problems.mq import evaluate

load_plugins()


@pytest.mark.parametrize("q", [2, 3, 7])
def test_bruteforce_evaluation_matches_problem_evaluate(q):
    inst = get_problem("mq").generate({"n": 9, "m": 11, "q": q}, seed=5)
    Q, L = inst.data["Q"], inst.data["L"]
    X = np.random.default_rng(0).integers(0, q, size=(200, 9))
    expected = np.array([evaluate(Q, L, x, q) for x in X])
    assert np.array_equal(evaluate_block(Q, L, X, q), expected)


@pytest.mark.parametrize("q", [2, 3, 7])
def test_bruteforce_solves_small_instance(q):
    problem = get_problem("mq")
    instance = problem.generate({"n": 6, "q": q}, seed=4)
    ops = OpCounter()
    solution = get_attack("mq-bruteforce").run(instance.public(), ops)
    assert problem.verify(instance, solution)
    assert 1 <= ops.value <= q**6


def test_bruteforce_on_overdetermined_returns_planted_solution():
    problem = get_problem("mq")
    instance = problem.generate({"n": 10, "mratio": 200}, seed=3)
    solution = get_attack("mq-bruteforce").run(instance.public(), OpCounter())
    # m = 2n: rozwiązanie jest (z prawdopodobieństwem ~1) jedyne
    assert np.array_equal(solution, instance.solution)


needs_sat = pytest.mark.skipif("mq-sat-cms" not in ATTACKS, reason="brak pycryptosat (requirements-sat.txt)")


@needs_sat
@pytest.mark.parametrize("attack_name", ["mq-sat-cms", "mq-sat-cnf"])
@pytest.mark.parametrize("n, mratio", [(8, 100), (10, 200), (12, 100)])
def test_sat_solves_small_instance(attack_name, n, mratio):
    problem = get_problem("mq")
    instance = problem.generate({"n": n, "mratio": mratio}, seed=n)
    ops = OpCounter()
    solution = get_attack(attack_name).run(instance.public(), ops)
    assert problem.verify(instance, solution)
    assert ops.value > 0


@needs_sat
def test_sat_creates_only_products_present_in_system():
    from pqcbench.attacks.mq_sat import encode

    inst = get_problem("mq").generate({"n": 10}, seed=2)
    Q = inst.data["Q"].copy()
    Q[:, 3, 7] = 0  # usuń jedną parę ze wszystkich równań
    from dataclasses import replace

    sparse = replace(inst, data={**inst.data, "Q": Q})
    present = {(i, j) for k in range(10) for i in range(10) for j in range(i + 1, 10) if Q[k, i, j] % 2}
    enc = encode(sparse, native_xor=True)
    assert enc.n_products == len(present) < 10 * 9 // 2
    assert (3, 7) not in present


@needs_sat
def test_sat_rejects_larger_field_and_detects_inconsistency():
    from pqcbench.attacks.mq_sat import encode
    from dataclasses import replace

    with pytest.raises(ValueError):
        get_attack("mq-sat-cms").run(get_problem("mq").generate({"n": 5, "q": 3}, seed=1).public(), OpCounter())
    inst = get_problem("mq").generate({"n": 6}, seed=1)
    empty = replace(inst, data={"Q": inst.data["Q"] * 0, "L": inst.data["L"] * 0, "b": np.ones_like(inst.data["b"])})
    assert encode(empty, native_xor=True).unsat
    assert get_attack("mq-sat-cms").run(empty.public(), OpCounter()) is None


def test_missing_sat_backend_is_reported_as_unavailable_not_crash():
    from pqcbench.core import UNAVAILABLE

    assert ("mq-sat-cms" in ATTACKS) or any("mq_sat" in k for k in UNAVAILABLE)


needs_sage = pytest.mark.skipif("mq-groebner" not in ATTACKS, reason="brak SageMath")


@needs_sage
@pytest.mark.parametrize("attack_name", ["mq-groebner-hybrid-g1", "mq-groebner-hybrid-g2", "mq-groebner-hybrid-g3"])
@pytest.mark.parametrize("q, n, mratio", [(2, 10, 200), (2, 12, 100), (3, 6, 200)])
def test_hybrid_groebner_solves_instance(attack_name, q, n, mratio):
    problem = get_problem("mq")
    instance = problem.generate({"n": n, "q": q, "mratio": mratio}, seed=n)
    ops = OpCounter()
    solution = get_attack(attack_name).run(instance.public(), ops)
    assert problem.verify(instance, solution)
    assert 1 <= ops.value <= q ** int(attack_name[-1])


@needs_sage
@pytest.mark.skipif("mq-groebner-brial" not in ATTACKS, reason="brak BRiAl (passagemath-brial)")
@pytest.mark.parametrize("n, mratio", [(8, 100), (10, 200), (12, 100), (10, 67)])
def test_groebner_brial_solves_instance(n, mratio):
    problem = get_problem("mq")
    instance = problem.generate({"n": n, "mratio": mratio}, seed=n)
    ops = OpCounter()
    solution = get_attack("mq-groebner-brial").run(instance.public(), ops)
    assert problem.verify(instance, solution)  # także przy wielu rozwiązaniach (mratio=67)
    assert ops.value > 0


@needs_sage
@pytest.mark.skipif("mq-groebner-brial" not in ATTACKS, reason="brak BRiAl (passagemath-brial)")
def test_groebner_brial_rejects_larger_field():
    instance = get_problem("mq").generate({"n": 5, "q": 3}, seed=1)
    with pytest.raises(ValueError):
        get_attack("mq-groebner-brial").run(instance.public(), OpCounter())
