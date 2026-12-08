"""Hybrydowy atak Gröbnera na MQ (Bettale-Faugère-Perret).

Zgadujemy wartości g zmiennych, podstawiamy je do układu i liczymy bazę
Gröbnera dla pozostałych n - g zmiennych. Iterujemy po q^g możliwych
zgadnięciach (w stałej kolejności) aż do trafienia. Mniej zmiennych
oznacza dużo tańszą bazę, ale trzeba przebadać średnio ok. q^g / 2 zgadnięć.

Ideał budujemy funkcją build_ideal z mq_groebner (z równaniami ciała);
zgadnięcie dodaje generatory x_i - c_i, a bazę liczy slimgb z Singulara.

Licznik ops to liczba przebadanych zgadnięć: czas tej metody ma grubą
wariancję (zależy, które zgadnięcie trafia), a licznik to pokazuje.

Wymaga Sage (import z mq_groebner zgłasza ImportError, gdy go brak).
"""

from __future__ import annotations

from itertools import product

import numpy as np

from pqcbench.attacks.mq_groebner import build_ideal, read_solution
from pqcbench.core import Attack, Instance, OpCounter, register_attack

ALGORITHM = "libsingular:slimgb"


class _MqGroebnerHybrid(Attack):
    problem = "mq"
    ops_unit = "przebadane zgadnięcia"
    #: liczba zgadywanych zmiennych
    guess = 1

    def run(self, instance: Instance, ops: OpCounter):
        q = instance.params["q"]
        R, ideal = build_ideal(instance)
        gens = list(ideal.gens())
        g = min(self.guess, R.ngens())
        x = R.gens()[:g]

        for values in product(range(q), repeat=g):
            ops.add(1)
            guessed = R.ideal(gens + [xi - c for xi, c in zip(x, values)])
            gb = guessed.groebner_basis(ALGORITHM)
            solution = read_solution(R, guessed, gb, q, ALGORITHM)
            if solution is not None:
                return solution
        return None


@register_attack
class MqGroebnerHybridG1(_MqGroebnerHybrid):
    name = "mq-groebner-hybrid-g1"
    guess = 1


@register_attack
class MqGroebnerHybridG2(_MqGroebnerHybrid):
    name = "mq-groebner-hybrid-g2"
    guess = 2


@register_attack
class MqGroebnerHybridG3(_MqGroebnerHybrid):
    name = "mq-groebner-hybrid-g3"
    guess = 3
