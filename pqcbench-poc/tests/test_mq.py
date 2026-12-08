import numpy as np
import pytest

from pqcbench.core import get_problem


def make(n=8, seed=7, **kw):
    return get_problem("mq").generate({"n": n, **kw}, seed)


@pytest.mark.parametrize("q", [2, 3, 7])
def test_planted_solution_is_valid(q):
    inst = make(n=10, q=q, m=12)
    assert get_problem("mq").verify(inst, inst.solution)
    assert inst.data["Q"].shape == (12, 10, 10)


def test_same_seed_same_instance():
    a, b = make(seed=3), make(seed=3)
    assert np.array_equal(a.data["Q"], b.data["Q"])
    assert np.array_equal(a.solution, b.solution)
    assert not np.array_equal(a.data["Q"], make(seed=4).data["Q"])


def test_verify_rejects_wrong():
    p, inst = get_problem("mq"), make()
    assert not p.verify(inst, None)
    assert not p.verify(inst, inst.solution[:-1])
    assert not p.verify(inst, inst.solution + 2)  # poza zakresem GF(2)
    wrong = inst.solution.copy()
    wrong[0] ^= 1
    assert not p.verify(inst, wrong)


def test_public_hides_solution():
    assert make().public().solution is None


def test_shuffle_keeps_planted_solution_valid():
    p, inst = get_problem("mq"), make(n=9, q=3, m=11)
    sh = p.shuffle(inst, np.random.default_rng(1))
    assert p.verify(sh, sh.solution)
    assert not np.array_equal(sh.data["b"], inst.data["b"]) or not np.array_equal(sh.solution, inst.solution)


def test_non_prime_q_rejected():
    with pytest.raises(ValueError):
        make(q=4)


@pytest.mark.parametrize("n, mratio, expected", [(10, 200, 20), (10, 100, 10), (12, 67, 9), (100, 67, 67), (7, 67, 5)])
def test_mratio_sets_number_of_equations(n, mratio, expected):
    inst = make(n=n, mratio=mratio)
    assert inst.params["m"] == expected
    assert inst.data["Q"].shape[0] == expected


def test_default_is_square_and_explicit_m_wins():
    assert make(n=9).params["m"] == 9
    assert make(n=9, m=13, mratio=200).params["m"] == 13


def test_mratio_must_be_positive():
    with pytest.raises(ValueError):
        make(mratio=0)
