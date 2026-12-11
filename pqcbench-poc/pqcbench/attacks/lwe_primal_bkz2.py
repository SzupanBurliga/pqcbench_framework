"""Atak pierwotny na LWE z BKZ 2.0 (progresywne BKZ z przycinaniem).

To samo osadzenie Kannana co w `lwe_primal.py`, ale redukcja to BKZ 2.0
z `fpylll.algorithms.bkz2`: enumeracja z przycinaniem, wstępne przetwarzanie
i rosnący rozmiar bloku (10, 20, ..., blok docelowy). Licznik: węzły
enumeracji z trace (wszystkich etapów).
"""

from __future__ import annotations

from pqcbench.attacks.bkz2_util import bkz2_reduce, lll_in_place
from pqcbench.attacks.lwe_primal import extract_secret, kannan_basis
from pqcbench.core import Attack, Instance, OpCounter, register_attack


class _LwePrimalBKZ2(Attack):
    problem = "lwe"
    ops_unit = "węzły enumeracji w BKZ"
    block_size = 20

    def run(self, instance: Instance, ops: OpCounter):
        A, b = instance.data["A"], instance.data["b"]
        q, eta = instance.params["q"], instance.params["eta"]
        basis = kannan_basis(A, b, q)
        lll_in_place(basis)
        ops.add(bkz2_reduce(basis, self.block_size))
        return extract_secret(basis, A.shape[1], eta)


@register_attack
class LwePrimalBKZ2_20(_LwePrimalBKZ2):
    name = "lwe-primal-bkz2-20"
    block_size = 20


@register_attack
class LwePrimalBKZ2_30(_LwePrimalBKZ2):
    name = "lwe-primal-bkz2-30"
    block_size = 30
