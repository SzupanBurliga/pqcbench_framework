from itertools import combinations
from math import comb

import numpy as np
import pytest

from pqcbench.core import ATTACKS, OpCounter, get_attack, get_problem, load_plugins
from pqcbench.problems.sd import gv_weight, rank_gf2
from pqcbench.runner import run_experiment

ISD_ATTACKS = ["sd-prange", "sd-lee-brickell-p1", "sd-lee-brickell-p2"]

load_plugins()
needs_sage = pytest.mark.skipif("sd-prange" not in ATTACKS, reason="brak SageMath")


def make(n=20, seed=7, **kw):
    return get_problem("sd").generate({"n": n, **kw}, seed)


def solve(attack_name, instance):
    ops = OpCounter()
    return get_attack(attack_name).run(instance.public(), ops), ops.value


def test_same_seed_gives_same_instance():
    a, b = make(seed=3), make(seed=3)
    assert np.array_equal(a.data["H"], b.data["H"])
    assert np.array_equal(a.solution, b.solution)
    assert not np.array_equal(a.data["H"], make(seed=4).data["H"])


@pytest.mark.parametrize("params", [{"n": 20}, {"n": 30, "k": 20, "t": 3}, {"n": 150}])
def test_planted_error_is_valid(params):
    inst = get_problem("sd").generate(params, seed=1)
    n, k, t = (inst.params[name] for name in ("n", "k", "t"))
    assert inst.data["H"].shape == (n - k, n)
    assert rank_gf2(inst.data["H"]) == n - k
    assert inst.solution.sum() == t
    assert get_problem("sd").verify(inst, inst.solution)


def test_rank_gf2():
    assert rank_gf2(np.eye(4, dtype=int)) == 4
    assert rank_gf2([[1, 1, 0], [0, 1, 1], [1, 0, 1]]) == 2  # nad Q rząd wynosi 3
    assert rank_gf2(np.zeros((2, 3), dtype=int)) == 0


@pytest.mark.parametrize("n", [10, 20, 60, 150])
def test_gv_weight_is_largest_ball_below_bound(n):
    t = gv_weight(n, n // 2)
    ball = sum(comb(n, i) for i in range(t + 1))
    assert ball <= 2 ** (n - n // 2) < ball + comb(n, t + 1)


@pytest.mark.parametrize("bad", [{"k": 0}, {"k": 20}, {"t": 0}, {"t": 21}])
def test_invalid_params_rejected(bad):
    with pytest.raises(ValueError):
        make(n=20, **bad)


def test_verify_rejects_wrong():
    p, inst = get_problem("sd"), make()
    e = inst.solution
    assert not p.verify(inst, None)
    assert not p.verify(inst, e[:-1])
    assert not p.verify(inst, e.astype(float))
    assert not p.verify(inst, e + 2)                   # poza GF(2)
    assert not p.verify(inst, np.roll(e, 1))           # dobra waga, zły syndrom
    # dobry syndrom, zła waga: e + niezerowe słowo kodowe
    H = inst.data["H"]
    words = ((np.arange(1, 2**12)[:, None] >> np.arange(20)) & 1)
    codeword = next(w for w in words if not np.any(H @ w % 2))
    other = (e + codeword) % 2
    assert np.array_equal(H @ other % 2, inst.data["s"])
    assert p.verify(inst, other) == (other.sum() == e.sum())


def test_public_hides_solution():
    assert make().public().solution is None


def test_shuffle_keeps_planted_error_valid():
    p, inst = get_problem("sd"), make(n=30)
    sh = p.shuffle(inst, np.random.default_rng(1))
    assert p.verify(sh, sh.solution)
    assert not np.array_equal(sh.data["H"], inst.data["H"])


@pytest.mark.parametrize("n, k", [(16, 8), (40, 20), (80, 10)])  # (80, 10): syndrom > 64 bity
def test_bruteforce_solves_and_counts_candidates(n, k):
    inst = make(n=n, k=k, t=3)
    e, ops = solve("sd-bruteforce", inst)
    assert get_problem("sd").verify(inst, e)
    # kandydaci idą w kolejności leksykograficznej: licznik = pozycja rozwiązania
    support = tuple(np.flatnonzero(e))
    assert ops == 1 + next(i for i, c in enumerate(combinations(range(n), 3)) if c == support)


def test_bruteforce_returns_none_without_solution():
    inst = make(n=16, t=1)
    inst.data["s"][:] = 0  # waga 1 i syndrom 0 wymagałyby zerowej kolumny w H
    assert np.all(inst.data["H"].any(axis=0))
    assert solve("sd-bruteforce", inst) == (None, 16)


@needs_sage
@pytest.mark.parametrize("attack_name", ISD_ATTACKS)
@pytest.mark.parametrize("params", [{"n": 20}, {"n": 40}, {"n": 60}, {"n": 41, "k": 30, "t": 1}])
def test_isd_solves_instance(attack_name, params):
    inst = get_problem("sd").generate(params, seed=5)
    e, ops = solve(attack_name, inst)
    assert get_problem("sd").verify(inst, e)
    assert ops >= 1


@needs_sage
def test_isd_is_reproducible():
    inst = make(n=60)
    (e1, ops1), (e2, ops2) = solve("sd-prange", inst), solve("sd-prange", inst)
    assert np.array_equal(e1, e2) and ops1 == ops2


@needs_sage
@pytest.mark.parametrize("attack_name, p", list(zip(ISD_ATTACKS, [0, 1, 2])))
def test_isd_iterations_match_theory(attack_name, p):
    """Średnia liczba iteracji ~ 1 / (rho * P[co najwyżej p błędów w I]).

    rho ~ 0.289 to odsetek odwracalnych losowych macierzy binarnych. Średnia z 200
    prób zmiennej geometrycznej ma błąd względny ~7%, więc dopuszczamy 35%.
    """
    n, k, t, trials = 40, 20, 4, 200
    good = sum(comb(t, i) * comb(n - t, k - i) for i in range(p + 1)) / comb(n, k)
    mean = np.mean([solve(attack_name, make(n=n, k=k, t=t, seed=s))[1] for s in range(trials)])
    assert mean == pytest.approx(1 / (0.289 * good), rel=0.35)


@needs_sage
def test_experiment_through_runner():
    rows = run_experiment("sd", ["sd-bruteforce", *ISD_ATTACKS], {"n": [20, 30]},
                          instances=1, repetitions=2, timeout=30, seed=1)
    assert len(rows) == 2 * 2 * 4
    assert all(r["status"] == "ok" and r["success"] and r["ops"] > 0 for r in rows)
