"""Ataki na SVP redukcją bazy (fpylll): LLL oraz LLL + BKZ.

Redukcja nie gwarantuje najkrótszego wektora, tylko krótki: LLL daje wektor
co najwyżej ~1.02^n razy dłuższy od lambda_1, BKZ z większym blokiem zbliża
się do lambda_1 kosztem czasu. Atak zwraca najkrótszy wiersz zredukowanej bazy;
sukces oznacza, że ten wiersz ma normę dokładnie lambda_1.
"""

from __future__ import annotations

import numpy as np
from fpylll import BKZ, GSO, LLL, IntegerMatrix
from fpylll.algorithms.bkz import BKZReduction

from pqcbench.core import Attack, Instance, OpCounter, register_attack
from pqcbench.problems.svp import to_numpy


def shortest_row(M: IntegerMatrix) -> np.ndarray:
    rows = to_numpy(M)
    norms = np.einsum("ij,ij->i", rows, rows)
    norms[norms == 0] = np.iinfo(np.int64).max
    return rows[int(np.argmin(norms))]


def lll_reduce(B: np.ndarray, ops: OpCounter | None = None) -> IntegerMatrix:
    """LLL na kopii bazy; opcjonalnie dolicza liczbę zamian wektorów."""
    M = IntegerMatrix.from_matrix(B.tolist())
    gso = GSO.Mat(M)
    gso.update_gso()
    lll = LLL.Reduction(gso)
    lll()
    if ops is not None:
        ops.add(lll.nswaps)
    return M


def bkz_reduce(M: IntegerMatrix, block_size: int) -> int:
    """BKZ w miejscu (po LLL). Zwraca liczbę węzłów enumeracji w BKZ."""
    bkz = BKZReduction(M)
    params = BKZ.Param(block_size=min(block_size, M.nrows), max_loops=8,
                       flags=BKZ.MAX_LOOPS | BKZ.AUTO_ABORT)
    bkz(params, tracer=True)
    return int(float(bkz.trace.sum("#enum")))


class _SvpReduction(Attack):
    problem = "svp"
    #: rozmiar bloku BKZ; None oznacza sam LLL
    block_size: int | None = None

    def run(self, instance: Instance, ops: OpCounter):
        if self.block_size is None:
            M = lll_reduce(instance.data["B"], ops)
        else:
            M = lll_reduce(instance.data["B"])
            ops.add(bkz_reduce(M, self.block_size))
        return shortest_row(M)


@register_attack
class SvpLLL(_SvpReduction):
    name = "svp-lll"
    ops_unit = "zamiany wektorów w LLL"
    block_size = None


@register_attack
class SvpBKZ10(_SvpReduction):
    name = "svp-bkz10"
    ops_unit = "węzły enumeracji w BKZ"
    block_size = 10


@register_attack
class SvpBKZ20(_SvpReduction):
    name = "svp-bkz20"
    ops_unit = "węzły enumeracji w BKZ"
    block_size = 20


@register_attack
class SvpBKZ30(_SvpReduction):
    name = "svp-bkz30"
    ops_unit = "węzły enumeracji w BKZ"
    block_size = 30
