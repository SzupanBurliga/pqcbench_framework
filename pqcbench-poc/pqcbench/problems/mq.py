"""Problem MQ (Multivariate Quadratic): układ równań kwadratowych nad GF(q).

Dane publiczne: układ F = (f_1, ..., f_m) oraz wektor b. Każde f_k to
wielomian stopnia <= 2 w n zmiennych nad GF(q), q pierwsze:

    f_k(x) = sum_{i<=j} Q[k,i,j] x_i x_j + sum_i L[k,i] x_i

Szukane: dowolne x w GF(q)^n takie, że F(x) = b. Instancja jest generowana
z ukrytym rozwiązaniem s (b = F(s)), więc rozwiązanie na pewno istnieje.
Nad GF(2) wyraz x_i^2 = x_i, więc diagonala Q pokrywa się z częścią liniową;
to nieszkodliwe, bo układ jest dalej poprawnie zdefiniowany.

Liczba równań m wynika z parametrów (pierwszy pasujący wariant wygrywa):

    m        jawna liczba równań (najwyższy priorytet)
    mratio   m = ceil(mratio * n / 100); liczba całkowita, więc działa w
             siatce `--grid` (parse_grid przyjmuje tylko liczby całkowite)
    (brak)   m = n, układ kwadratowy (obecne zachowanie)

    mratio=200  m = 2n           nadokreślony (jak Fukuoka MQ Challenge, typy I-III)
    mratio=100  m = n            kwadratowy (domyślny)
    mratio=67   m = ceil(0.67n)  podokreślony (jak typ IV)
"""

from __future__ import annotations

import numpy as np

from pqcbench.core import Instance, Problem, register_problem


def evaluate(Q: np.ndarray, L: np.ndarray, x: np.ndarray, q: int) -> np.ndarray:
    """Oblicza F(x) mod q. Q ma kształt (m,n,n) (górnotrójkątna), L (m,n)."""
    x = np.asarray(x, dtype=np.int64) % q
    quad = np.einsum("kij,i,j->k", Q, x, x)
    lin = L @ x
    return np.mod(quad + lin, q)


def equations(n: int, params: dict) -> int:
    """Liczba równań: jawne `m`, inaczej `mratio` (% n, w górę), inaczej n."""
    if "m" in params:
        return int(params["m"])
    ratio = int(params.get("mratio", 100))
    if ratio < 1:
        raise ValueError(f"mratio musi być >= 1, dostałem {ratio}")
    return -(-ratio * n // 100)  # ceil bez błędów zmiennoprzecinkowych


def _is_prime(q: int) -> bool:
    return q >= 2 and all(q % d for d in range(2, int(q**0.5) + 1))


@register_problem
class MQ(Problem):
    name = "mq"
    size_param = "n"

    defaults = {"q": 2}

    def generate(self, params: dict, seed: int) -> Instance:
        p = {**self.defaults, **params}
        n = int(p["n"])
        m = equations(n, p)
        q = int(p["q"])
        if not _is_prime(q):
            raise ValueError(f"q musi być liczbą pierwszą, dostałem {q}")
        rng = np.random.default_rng(seed)

        Q = np.triu(rng.integers(0, q, size=(m, n, n), dtype=np.int64))
        L = rng.integers(0, q, size=(m, n), dtype=np.int64)
        s = rng.integers(0, q, size=n, dtype=np.int64)
        b = evaluate(Q, L, s, q)

        return Instance(
            problem=self.name,
            params={"n": n, "m": m, "q": q},
            data={"Q": Q, "L": L, "b": b},
            solution=s,
            seed=int(seed),
        )

    def verify(self, instance: Instance, solution) -> bool:
        """Akceptuje każde x spełniające F(x) = b, nie tylko ukryte s."""
        if solution is None:
            return False
        x = np.asarray(solution)
        n, q = instance.params["n"], instance.params["q"]
        if x.shape != (n,) or not np.issubdtype(x.dtype, np.integer):
            return False
        if np.any(x < 0) or np.any(x >= q):
            return False
        d = instance.data
        return bool(np.array_equal(evaluate(d["Q"], d["L"], x, q), d["b"]))

    def shuffle(self, instance: Instance, rng: np.random.Generator) -> Instance:
        """Losowo permutuje równania i zmienne (rozwiązanie permutowane razem)."""
        d = instance.data
        m, n = d["L"].shape
        eq = rng.permutation(m)
        var = rng.permutation(n)
        Q = d["Q"][eq][:, var][:, :, var]
        # permutacja zmiennych psuje górnotrójkątność: przywróć ją
        # (x_i x_j == x_j x_i, więc wyrazy z dolnego trójkąta dodajemy do górnego)
        q = instance.params["q"]
        Q = np.mod(np.triu(Q) + np.triu(np.swapaxes(Q, 1, 2), k=1), q)
        return Instance(
            problem=instance.problem,
            params=dict(instance.params),
            data={"Q": Q, "L": d["L"][eq][:, var], "b": d["b"][eq]},
            solution=np.asarray(instance.solution)[var],
            seed=instance.seed,
        )
