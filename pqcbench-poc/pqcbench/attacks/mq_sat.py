"""Atak na MQ przez SAT (tylko GF(2)): CryptoMiniSat (pycryptosat).

Kodowanie:
  * zmienne x_1..x_n to zmienne SAT 1..n;
  * każdy iloczyn x_i x_j (i < j), który faktycznie występuje w jakimś
    równaniu, dostaje (leniwie) zmienną pomocniczą y_ij z trzema klauzulami
    y_ij <-> x_i AND x_j;
  * nad GF(2) x_i^2 = x_i, więc diagonala Q[k,i,i] dodaje się do części
    liniowej (nie ma zmiennych y_ii);
  * równanie f_k(x) = b_k to XOR podzbioru zmiennych {x_i, y_ij} = b_k.

Dwa warianty (rejestrowane osobno, bo ich porównanie jest wynikiem):
  mq-sat-cms  XOR-y trafiają do solvera natywnie (add_xor_clause)
  mq-sat-cnf  ten sam solver, ale XOR-y łamane na kawałki o <= 4 zmiennych
              ze zmiennymi pomocniczymi i zapisane czystymi klauzulami

Naiwny zapis XOR-a długości L w CNF to 2^(L-1) klauzul, a L rośnie jak
n^2/2, więc bez cięcia solver by nie wystartował.

Licznik ops: pycryptosat nie udostępnia liczby konfliktów, więc liczymy
rozmiar instancji: klauzule CNF + klauzule XOR przekazane solverowi.
Czas kodowania do CNF NIE wchodzi do ops, ale jest wliczony w czas
uruchomienia (mierzony przez framework); osobno można go zmierzyć funkcją
`encode()` (patrz README, sekcja MQ, Uwagi techniczne).

Moduł wymaga biblioteki pycryptosat (requirements-sat.txt); bez niej
zgłasza ImportError i trafia do UNAVAILABLE.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product

import numpy as np

try:
    from pycryptosat import Solver
except ImportError as exc:  # load_plugins łapie wyłącznie ImportError
    raise ImportError(
        "mq-sat-* wymaga pycryptosat: pip install -r requirements-sat.txt"
    ) from exc

from pqcbench.core import Attack, Instance, OpCounter, register_attack

#: najdłuższy XOR (w zmiennych) zapisywany klauzulami w wariancie CNF (2^(k-1) klauzul)
CNF_XOR_LEN = 4


@dataclass
class Encoding:
    n_vars: int
    clauses: list[list[int]] = field(default_factory=list)
    xors: list[tuple[list[int], bool]] = field(default_factory=list)  # (zmienne, prawa strona)
    n_products: int = 0  # liczba zmiennych y_ij
    unsat: bool = False  # równanie bez wyrazów z b_k = 1


def xor_to_cnf(variables: list[int], rhs: bool) -> list[list[int]]:
    """Klauzule CNF dla v_1 xor ... xor v_k = rhs (zakazują złej parzystości)."""
    clauses = []
    for values in product((0, 1), repeat=len(variables)):
        if sum(values) % 2 != int(rhs):
            clauses.append([-v if val else v for v, val in zip(variables, values)])
    return clauses


def encode(instance: Instance, native_xor: bool) -> Encoding:
    """Koduje instancję MQ nad GF(2). Zmienne 1..n to x_0..x_{n-1}."""
    if instance.params["q"] != 2:
        raise ValueError("mq-sat-* obsługuje tylko GF(2)")
    Q, L, b = instance.data["Q"], instance.data["L"], instance.data["b"]
    m, n = L.shape
    enc = Encoding(n_vars=n)
    product_var: dict[tuple[int, int], int] = {}

    def fresh() -> int:
        enc.n_vars += 1
        return enc.n_vars

    def product_of(i: int, j: int) -> int:
        if (i, j) not in product_var:
            y = fresh()
            xi, xj = i + 1, j + 1
            enc.clauses.extend([[-y, xi], [-y, xj], [y, -xi, -xj]])
            product_var[(i, j)] = y
        return product_var[(i, j)]

    for k in range(m):
        terms: list[int] = []
        for i in range(n):
            if (int(Q[k, i, i]) + int(L[k, i])) % 2:
                terms.append(i + 1)
            for j in range(i + 1, n):
                if int(Q[k, i, j]) % 2:
                    terms.append(product_of(i, j))
        rhs = bool(int(b[k]) % 2)
        if not terms:
            enc.unsat |= rhs
            continue
        if native_xor:
            enc.xors.append((terms, rhs))
            continue
        # CNF: y = t1 xor t2 xor t3 (XOR 4 zmiennych = 0), y zastępuje te wyrazy
        while len(terms) > CNF_XOR_LEN:
            head, terms = terms[: CNF_XOR_LEN - 1], terms[CNF_XOR_LEN - 1 :]
            y = fresh()
            enc.clauses.extend(xor_to_cnf(head + [y], False))
            terms.append(y)
        enc.clauses.extend(xor_to_cnf(terms, rhs))
    enc.n_products = len(product_var)
    return enc


class _MqSat(Attack):
    problem = "mq"
    ops_unit = "klauzule w instancji SAT"
    native_xor = True

    def run(self, instance: Instance, ops: OpCounter):
        n = instance.data["L"].shape[1]
        enc = encode(instance, self.native_xor)
        ops.add(len(enc.clauses) + len(enc.xors))
        if enc.unsat:
            return None
        solver = Solver()
        for clause in enc.clauses:
            solver.add_clause(clause)
        for variables, rhs in enc.xors:
            solver.add_xor_clause(variables, rhs)
        satisfiable, model = solver.solve()
        if not satisfiable:
            return None
        return np.array([1 if model[i + 1] else 0 for i in range(n)], dtype=np.int64)


@register_attack
class MqSatCms(_MqSat):
    name = "mq-sat-cms"
    native_xor = True


@register_attack
class MqSatCnf(_MqSat):
    name = "mq-sat-cnf"
    native_xor = False
