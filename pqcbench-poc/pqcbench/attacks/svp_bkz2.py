"""Ataki na SVP: progresywne BKZ 2.0 (przycinanie, preprocessing, auto-abort).

Ten sam algorytm redukcji co w `lwe_primal_bkz2.py`, tylko na kracie q-arnej
SVP, więc wyniki obu rodzin można porównać wprost. Zwraca najkrótszy wiersz
zredukowanej bazy. Licznik: węzły enumeracji z trace.
"""

from __future__ import annotations

from pqcbench.attacks.bkz2_util import bkz2_reduce
from pqcbench.attacks.svp_reduction import lll_reduce, shortest_row
from pqcbench.core import Attack, Instance, OpCounter, register_attack


class _SvpBKZ2(Attack):
    problem = "svp"
    ops_unit = "węzły enumeracji w BKZ"
    block_size = 20

    def run(self, instance: Instance, ops: OpCounter):
        M = lll_reduce(instance.data["B"])
        ops.add(bkz2_reduce(M, self.block_size))
        return shortest_row(M)


@register_attack
class SvpBKZ2_20(_SvpBKZ2):
    name = "svp-bkz2-20"
    block_size = 20


@register_attack
class SvpBKZ2_30(_SvpBKZ2):
    name = "svp-bkz2-30"
    block_size = 30
