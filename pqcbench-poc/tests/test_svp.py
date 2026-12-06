import numpy as np
import pytest
from fpylll import BKZ, IntegerMatrix

from pqcbench.core import ATTACKS, OpCounter, get_attack, get_problem, load_plugins
from pqcbench.problems.svp import in_lattice, random_unimodular

SVP_ATTACKS = ["svp-lll", "svp-bkz10", "svp-bkz20", "svp-bkz30",
               "svp-enum", "svp-enum-bkz20", "svp-enum-pruned"]


@pytest.fixture(autouse=True)
def no_cache(monkeypatch):
    """Testy zawsze liczą lambda_1 od nowa i nie zapisują nic na dysk."""
    monkeypatch.setenv("PQCBENCH_CACHE", "")


def abs_det(M):
    return abs(np.linalg.det(M.astype(float)))


def make(n=20, seed=7, **kw):
    return get_problem("svp").generate({"n": n, **kw}, seed)


def test_same_seed_gives_same_instance():
    a, b = make(seed=3), make(seed=3)
    assert np.array_equal(a.data["B"], b.data["B"])
    assert a.solution["norm2"] == b.solution["norm2"]
    assert not np.array_equal(a.data["B"], make(seed=4).data["B"])


def test_basis_is_qary_and_planted_vector_is_valid():
    inst = make(n=16)
    B, A, q = inst.data["B"], inst.solution["A"], inst.params["q"]
    assert B.shape == (16, 16)
    assert abs_det(B) == pytest.approx(float(q) ** inst.params["k"], rel=1e-9)
    assert all(in_lattice(row, A, q) for row in B)
    assert get_problem("svp").verify(inst, inst.solution["vector"])


@pytest.mark.parametrize("n", [10, 20, 30])
def test_lambda1_matches_independent_fplll_hkz(n):
    """lambda_1 z generatora == ||b_1|| po BKZ z blokiem n (C++ fplll, bez przycinania).

    Przy bloku równym wymiarowi BKZ rozwiązuje SVP dla całej kraty, więc b_1
    jest najkrótszym wektorem; to inna ścieżka kodu niż enumeracja generatora.
    """
    inst = make(n=n, seed=n)
    M = IntegerMatrix.from_matrix(inst.data["B"].tolist())
    BKZ.reduction(M, BKZ.Param(block_size=n))
    b1 = [M[0, j] for j in range(n)]
    assert sum(x * x for x in b1) == inst.solution["norm2"]


def test_lambda1_below_trivial_vectors():
    """q*e_i są w kracie; najkrótszy wektor musi być od nich dużo krótszy."""
    inst = make(n=30)
    assert inst.solution["norm2"] < inst.params["q"] ** 2


def test_verify_rejects_invalid_vectors():
    problem, inst = get_problem("svp"), make()
    v = inst.solution["vector"]
    assert not problem.verify(inst, None)
    assert not problem.verify(inst, np.zeros_like(v))           # wektor zerowy
    assert not problem.verify(inst, v[:-1])                     # zły wymiar
    assert not problem.verify(inst, v.astype(float))            # nie całkowity
    off = v.copy()
    off[-1] += 1                                                # poza kratą
    assert not problem.verify(inst, off)
    assert not problem.verify(inst, 2 * v)                      # w kracie, za długi
    assert problem.verify(inst, -v)


def test_quality_is_approximation_factor():
    problem, inst = get_problem("svp"), make()
    v = inst.solution["vector"]
    assert problem.quality(inst, v) == pytest.approx(1.0)
    assert problem.quality(inst, 3 * v) == pytest.approx(3.0)
    assert problem.quality(inst, None) is None


def test_public_copy_hides_solution():
    assert make().public().solution is None


def test_random_unimodular_has_det_one():
    U = random_unimodular(12, np.random.default_rng(0))
    assert abs_det(U) == pytest.approx(1.0)


def test_shuffle_gives_new_basis_of_same_lattice():
    problem, inst = get_problem("svp"), make(n=20)
    shuffled = problem.shuffle(inst, np.random.default_rng(1))
    B = shuffled.data["B"]
    assert not np.array_equal(B, inst.data["B"])
    A, q = inst.solution["A"], inst.params["q"]
    assert all(in_lattice(row, A, q) for row in B)
    # ta sama krata: ten sam wyznacznik i to samo lambda_1
    assert abs_det(B) == pytest.approx(abs_det(inst.data["B"]), rel=1e-9)
    assert shuffled.solution["norm2"] == inst.solution["norm2"]


def test_all_svp_attacks_registered():
    load_plugins()
    assert set(SVP_ATTACKS) <= set(ATTACKS)


@pytest.mark.parametrize("attack_name", SVP_ATTACKS)
def test_attack_returns_lattice_vector(attack_name):
    """Każdy atak zwraca niezerowy wektor kraty i zgłasza operacje."""
    problem = get_problem("svp")
    inst = problem.shuffle(make(n=24, seed=5), np.random.default_rng(0))
    ops = OpCounter()
    v = get_attack(attack_name).run(inst.public(), ops)
    assert problem.quality(inst, v) is not None and problem.quality(inst, v) >= 1.0
    assert ops.value >= 0


@pytest.mark.parametrize("attack_name", ["svp-enum", "svp-enum-bkz20", "svp-bkz30"])
@pytest.mark.parametrize("n", [10, 24, 32])
def test_exact_attacks_solve_svp(attack_name, n):
    """Pełna enumeracja (i BKZ z blokiem >= n) zawsze daje lambda_1."""
    if attack_name == "svp-bkz30" and n > 30:
        pytest.skip("BKZ-30 jest dokładny tylko dla n <= 30")
    problem = get_problem("svp")
    inst = problem.shuffle(make(n=n, seed=n + 1), np.random.default_rng(n))
    v = get_attack(attack_name).run(inst.public(), OpCounter())
    assert problem.verify(inst, v)


def test_enum_counts_nodes():
    ops = OpCounter()
    get_attack("svp-enum").run(make(n=30).public(), ops)
    assert ops.value > 30


def test_lll_solves_small_lattice():
    problem, inst = get_problem("svp"), make(n=10, seed=2)
    assert problem.verify(inst, get_attack("svp-lll").run(inst.public(), OpCounter()))


def test_pruned_enumeration_path_returns_lattice_vector():
    """Od n = PRUNE_FROM atak używa przycinania; wynik nadal musi być wektorem kraty."""
    from pqcbench.attacks.svp_enum import PRUNE_FROM

    problem = get_problem("svp")
    inst = problem.shuffle(make(n=PRUNE_FROM + 6, seed=3), np.random.default_rng(2))
    ops = OpCounter()
    v = get_attack("svp-enum-pruned").run(inst.public(), ops)
    assert problem.quality(inst, v) >= 1.0
    assert ops.value > 0
