"""Atak BDD na LWE: algorytm najbliższej płaszczyzny Babaia na kracie q-arnej.

Zamiast osadzenia Kannana (atak pierwotny) budujemy kratę q-arną wymiaru m

    L = { x w Z^m : x = A*s mod q dla pewnego s },

w której b leży blisko wektora A*s (odległość to mały błąd e). Kratę
redukujemy (LLL albo BKZ-20), potem Babai znajduje wektor kraty najbliższy b
i z różnicy e = b - v odczytujemy s, rozwiązując układ A*s = b - e (mod q).

Baza kraty: bierzemy n wierszy A, które są niezależne modulo q (A1), i niech
C = A2 * A1^-1 (mod q) dla pozostałych wierszy (A2). Wtedy

    L = { (x1, x2) : x2 = C*x1 (mod q) },  baza: [ I_n | C^T ]
                                                  [ 0   | q*I_(m-n) ]

Licznik operacji jak w ataku pierwotnym: zamiany wektorów w LLL (wariant LLL)
albo węzły enumeracji w BKZ (wariant BKZ-20); samo Babai kosztuje tylko O(m^2).
"""

from __future__ import annotations

import numpy as np
from fpylll import GSO, IntegerMatrix

from pqcbench.attacks.svp_reduction import bkz_reduce, lll_reduce
from pqcbench.core import Attack, Instance, OpCounter, register_attack
from pqcbench.problems.lwe import centered


def invert_mod(M: np.ndarray, q: int):
    """Odwrotność macierzy kwadratowej modulo q (q pierwsze) albo None, gdy osobliwa."""
    n = M.shape[0]
    work = np.concatenate([np.mod(M, q), np.eye(n, dtype=np.int64)], axis=1)
    for col in range(n):
        pivots = np.flatnonzero(work[col:, col])
        if pivots.size == 0:
            return None
        pivot = col + int(pivots[0])
        work[[col, pivot]] = work[[pivot, col]]
        work[col] = work[col] * pow(int(work[col, col]), -1, q) % q
        for row in np.flatnonzero(work[:, col]):
            if row != col:
                work[row] = (work[row] - work[row, col] * work[col]) % q
    return work[:, n:]


def independent_rows(A: np.ndarray, q: int) -> list[int]:
    """Indeksy n wierszy A (m x n), niezależnych modulo q (zachłannie)."""
    m, n = A.shape
    reduced: list[tuple[int, np.ndarray]] = []  # (kolumna wiodąca, wiersz o wiodącej 1)
    chosen: list[int] = []
    for i in range(m):
        row = np.mod(A[i], q)
        for lead, base in reduced:
            if row[lead]:
                row = (row - row[lead] * base) % q
        nonzero = np.flatnonzero(row)
        if nonzero.size == 0:
            continue
        lead = int(nonzero[0])
        reduced.append((lead, row * pow(int(row[lead]), -1, q) % q))
        chosen.append(i)
        if len(chosen) == n:
            break
    return chosen


def qary_lattice(A: np.ndarray, q: int):
    """(baza kraty, indeksy wierszy A1, indeksy pozostałych wierszy) albo None."""
    m, n = A.shape
    first = independent_rows(A, q)
    if len(first) < n:
        return None
    rest = [i for i in range(m) if i not in set(first)]
    inverse = invert_mod(A[first], q)
    C = (A[rest] @ inverse) % q  # (m-n) x n
    d = m
    rows = np.zeros((d, d), dtype=np.int64)
    rows[:n, :n] = np.eye(n, dtype=np.int64)
    rows[:n, n:] = C.T
    rows[n:, n:] = q * np.eye(m - n, dtype=np.int64)
    return IntegerMatrix.from_matrix(rows.tolist()), first, rest


def solve_secret(A: np.ndarray, b: np.ndarray, e: np.ndarray, q: int, first: list[int]):
    """s z A1*s = b1 - e1 (mod q); None, gdy A1 jest osobliwa."""
    inverse = invert_mod(A[first], q)
    if inverse is None:
        return None
    return centered(inverse @ ((b[first] - e[first]) % q), q)


class _LweBDD(Attack):
    problem = "lwe"
    #: rozmiar bloku BKZ; None oznacza sam LLL
    block_size: int | None = None

    def run(self, instance: Instance, ops: OpCounter):
        A, b = instance.data["A"], instance.data["b"]
        q, eta = instance.params["q"], instance.params["eta"]
        m, n = A.shape
        built = qary_lattice(A, q)
        if built is None:
            return None
        basis, first, rest = built

        if self.block_size is None:
            M = lll_reduce(np.array([[basis[i, j] for j in range(m)] for i in range(m)],
                                    dtype=np.int64), ops)
        else:
            M = lll_reduce(np.array([[basis[i, j] for j in range(m)] for i in range(m)],
                                    dtype=np.int64))
            ops.add(bkz_reduce(M, self.block_size))

        # cel w kolejności współrzędnych kraty: (b na wierszach first, b na wierszach rest)
        target = [int(x) for x in np.concatenate([b[first], b[rest]])]
        gso = GSO.Mat(M)
        gso.update_gso()
        coeffs = gso.babai(target)
        closest = np.array(M.multiply_left(list(coeffs)), dtype=np.int64)
        error = np.mod(np.array(target) - closest + q // 2, q) - q // 2  # reprezentant z (-q/2, q/2]
        if np.abs(error).max() > eta:
            return None
        e = np.empty(m, dtype=np.int64)
        e[first + rest] = error
        s = solve_secret(A, b, e, q, first)
        if s is None or np.abs(s).max() > 1:
            return None
        return s


@register_attack
class LweBddLLL(_LweBDD):
    name = "lwe-bdd-lll"
    ops_unit = "zamiany wektorów w LLL"
    block_size = None


@register_attack
class LweBddBKZ20(_LweBDD):
    name = "lwe-bdd-bkz20"
    ops_unit = "węzły enumeracji w BKZ"
    block_size = 20
