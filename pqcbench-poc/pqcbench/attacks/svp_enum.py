"""Ataki na SVP enumeracją (fpylll).

svp-enum          podręcznikowa pełna enumeracja: LLL, potem Schnorr–Euchner
                  bez przycinania w kuli o promieniu ||b_1||. Zawsze dokładna,
                  czas rośnie jak 2^O(n^2) po LLL, więc to "atak wyczerpujący"
                  tej rodziny i punkt odniesienia dla pozostałych metod.
svp-enum-bkz20    pełna enumeracja po silniejszym wstępie (BKZ-20) i z promieniem
                  1.05*GH(L); nadal dokładna (gdy kula jest pusta, powtarza
                  z promieniem ||b_1||), ale drzewo jest dużo mniejsze.
svp-enum-pruned   enumeracja z przycinaniem (Gama–Nguyen–Regev) po BKZ-20:
                  fpylll dobiera współczynniki przycinania tak, by najkrótszy
                  wektor został znaleziony z prawdopodobieństwem ~0.9. Dużo
                  szybsza, ale czasem zwraca dłuższy wektor albo nic.

Licznik operacji: węzły drzewa enumeracji (w wariantach z BKZ także węzły
enumeracji wykonane wewnątrz BKZ).
"""

from __future__ import annotations

import numpy as np
from fpylll import GSO, Enumeration, EnumerationError, Pruning
from fpylll.util import gaussian_heuristic

from pqcbench.attacks.svp_reduction import bkz_reduce, lll_reduce, shortest_row
from pqcbench.core import Attack, Instance, OpCounter, register_attack
from pqcbench.problems.svp import enum_nodes, full_enumeration

#: poniżej tego wymiaru przycinanie nic nie daje (fplll też go tam nie stosuje),
#: a jego optymalizator bywa niestabilny numerycznie, więc enumerujemy w pełni
PRUNE_FROM = 30


@register_attack
class SvpEnum(Attack):
    name = "svp-enum"
    problem = "svp"
    ops_unit = "węzły enumeracji"

    def run(self, instance: Instance, ops: OpCounter):
        M = lll_reduce(instance.data["B"])
        vector, nodes = full_enumeration(M)
        ops.add(nodes)
        return vector


@register_attack
class SvpEnumBKZ20(Attack):
    name = "svp-enum-bkz20"
    problem = "svp"
    ops_unit = "węzły enumeracji (z BKZ)"

    def run(self, instance: Instance, ops: OpCounter):
        M = lll_reduce(instance.data["B"])
        ops.add(bkz_reduce(M, 20))
        vector, nodes = full_enumeration(M, gh_factor=1.05)
        ops.add(nodes)
        return vector


@register_attack
class SvpEnumPruned(Attack):
    name = "svp-enum-pruned"
    problem = "svp"
    ops_unit = "węzły enumeracji (z BKZ)"
    #: docelowe prawdopodobieństwo znalezienia najkrótszego wektora
    target = 0.9

    def run(self, instance: Instance, ops: OpCounter):
        M = lll_reduce(instance.data["B"])
        ops.add(bkz_reduce(M, 20))
        n = M.nrows
        if n < PRUNE_FROM:
            vector, nodes = full_enumeration(M, gh_factor=1.05)
            ops.add(nodes)
            return vector

        gso = GSO.Mat(M)
        gso.update_gso()
        r = [gso.get_r(i, i) for i in range(n)]
        radius = min(r[0], 1.05**2 * gaussian_heuristic(r))
        # koszt wstępu ~n^3: przy domyślnym, dużo większym koszcie optymalizator
        # fplll dla małych n zwraca NaN i kończy proces (std::range_error)
        pruning = Pruning.run(radius, float(n**3), r, self.target,
                              flags=Pruning.GRADIENT | Pruning.HALF)

        enum = Enumeration(gso)
        try:
            _, coeffs = enum.enumerate(0, n, radius, 0, pruning=pruning.coefficients)[0]
            vector = np.array(M.multiply_left([int(round(c)) for c in coeffs]), dtype=np.int64)
        except EnumerationError:  # w przyciętym drzewie nic nie ma: zwracamy b_1 po BKZ
            vector = shortest_row(M)
        finally:
            ops.add(enum_nodes(enum, n))
        return vector if np.any(vector) else shortest_row(M)
