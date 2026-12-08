"""Atak na MQ przez bazę Gröbnera (SageMath / Singular).

Do układu F(x) = b dodajemy równania ciała x_i^q - x_i = 0, co daje ideał
zerowymiarowy i radykalny, którego punkty to dokładnie rozwiązania nad GF(q).
Liczymy bazę Gröbnera (degrevlex) wybranym algorytmem, a rozwiązanie
odczytujemy z bazy; gdy baza nie jest liniowa, rozwiązujemy ideał (variety).

Import Sage jest wymagany: bez niego moduł trafia do UNAVAILABLE.
"""

from __future__ import annotations

import numpy as np

try:
    from sage.all import GF, PolynomialRing
except ImportError:  # modularyzowana instalacja (passagemath)
    from sage.all__sagemath_singular import GF, PolynomialRing

from pqcbench.core import Attack, Instance, OpCounter, register_attack


def build_ideal(instance: Instance, algorithm_ring_order: str = "degrevlex"):
    """Buduje ideał {F(x) - b} + {x_i^q - x_i} w pierścieniu wielomianów nad GF(q)."""
    Q, L, b = instance.data["Q"], instance.data["L"], instance.data["b"]
    m, n = L.shape
    q = instance.params["q"]
    R = PolynomialRing(GF(q), n, "x", order=algorithm_ring_order)
    x = R.gens()
    eqs = []
    for k in range(m):
        f = R(-int(b[k]))
        for i in range(n):
            if L[k, i]:
                f += int(L[k, i]) * x[i]
            for j in range(i, n):
                if Q[k, i, j]:
                    f += int(Q[k, i, j]) * x[i] * x[j]
        eqs.append(f)
    eqs += [v**q - v for v in x]
    return R, R.ideal(eqs)


def _linear_solution(R, gb):
    """Jeśli baza to n wielomianów postaci x_i - c_i, zwraca wektor c, inaczej None."""
    n = R.ngens()
    if len(gb) != n or any(p.degree() != 1 for p in gb):
        return None
    sol = {}
    for p in gb:
        lm = p.lm()
        if p.total_degree() != 1 or len(p.monomials()) > 2:
            return None
        idx = R.gens().index(lm)
        sol[idx] = int(-p.constant_coefficient() / p.lc())
    if len(sol) != n:
        return None
    return np.array([sol[i] for i in range(n)], dtype=np.int64)


def read_solution(R, ideal, gb, q: int, algorithm: str = ""):
    """Wyciąga jedno rozwiązanie z bazy Gröbnera albo None (układ sprzeczny).

    Gdy rozwiązań jest więcej niż jedno, baza nie jest liniowa. Wtedy
    ustalamy po jednej zmiennej i liczymy bazę od nowa (każdy krok upraszcza
    układ), zamiast używać wolnego Ideal.variety().
    """
    if list(gb) == [R.one()]:
        return None
    sol = _linear_solution(R, gb)
    if sol is not None:
        return sol
    # zmienna z wiodącego jednomianu pierwszego nieliniowego wielomianu
    nonlinear = next(p for p in gb if p.degree() > 1 or len(p.lm().variables()) != 1)
    var = nonlinear.lm().variables()[0]
    for c in range(q):
        sub = R.ideal(list(gb) + [var - c])
        sub_gb = sub.groebner_basis(algorithm) if algorithm else sub.groebner_basis()
        result = read_solution(R, sub, sub_gb, q, algorithm)
        if result is not None:
            return result
    return None


class _MqGroebner(Attack):
    problem = "mq"
    ops_unit = "wielomiany w bazie Gröbnera"
    #: algorytm przekazywany do Ideal.groebner_basis (Singular/Sage)
    algorithm = ""

    def run(self, instance: Instance, ops: OpCounter):
        R, ideal = build_ideal(instance)
        gb = ideal.groebner_basis(self.algorithm) if self.algorithm else ideal.groebner_basis()
        ops.add(len(gb))
        return read_solution(R, ideal, gb, instance.params["q"], self.algorithm)


@register_attack
class MqGroebnerDefault(_MqGroebner):
    name = "mq-groebner"
    algorithm = ""  # domyślny wybór Sage (Singular std/slimgb)


@register_attack
class MqGroebnerSlimgb(_MqGroebner):
    name = "mq-groebner-slimgb"
    algorithm = "libsingular:slimgb"


# --- wariant dla GF(2): wielomiany boolowskie (PolyBoRi/BRiAl) ---------------
# Pierścień boolowski ma wbudowane x_i^2 = x_i, więc nie dodajemy równań ciała
# i wielomiany są małe. Zwykle ok. 2x szybciej niż ogólny Singular przy n ~ 20.


def _boolean_system(instance: Instance):
    from sage.rings.polynomial.pbori.pbori import BooleanPolynomialRing

    Q, L, b = instance.data["Q"], instance.data["L"], instance.data["b"]
    m, n = L.shape
    B = BooleanPolynomialRing(n, "x", order="degrevlex")
    x = B.gens()
    eqs = []
    for k in range(m):
        f = B(int(b[k]) % 2)
        for i in range(n):
            if (int(Q[k, i, i]) + int(L[k, i])) % 2:  # x_i^2 = x_i
                f += x[i]
            for j in range(i + 1, n):
                if Q[k, i, j] % 2:
                    f += x[i] * x[j]
        eqs.append(f)
    return B, eqs


def _boolean_solution(B, gb):
    """Rozwiązanie z bazy Gröbnera nad GF(2) (ustalanie zmiennych, gdy jest ich wiele)."""
    n = B.n_variables()
    if any(g.is_one() for g in gb):
        return None
    fixed = {}
    for g in gb:
        if g.deg() == 1 and len(g.terms()) <= 2:
            # indeks z nazwy zmiennej (index() na jednomianach bywa odwrócony)
            fixed[int(str(g.lead())[1:])] = int(g.constant_coefficient())
    if len(fixed) == n:
        return np.array([fixed[i] for i in range(n)], dtype=np.int64)
    free = next(i for i in range(n) if i not in fixed)
    for c in (0, 1):
        result = _boolean_solution(B, list(B.ideal(gb + [B.gen(free) + c]).groebner_basis()))
        if result is not None:
            return result
    return None


@register_attack
class MqGroebnerBrial(Attack):
    name = "mq-groebner-brial"
    problem = "mq"
    ops_unit = "wielomiany w bazie Gröbnera"

    def run(self, instance: Instance, ops: OpCounter):
        if instance.params["q"] != 2:
            raise ValueError("mq-groebner-brial obsługuje tylko GF(2)")
        B, eqs = _boolean_system(instance)
        gb = list(B.ideal(eqs).groebner_basis())
        ops.add(len(gb))
        return _boolean_solution(B, gb)
