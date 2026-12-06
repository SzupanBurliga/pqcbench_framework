"""Problem dekodowania syndromu (Syndrome Decoding, SD) nad GF(2).

Dane publiczne: macierz kontroli parzystości H (r x n, r = n - k), syndrom
s = H*e mod 2 oraz waga t. Szukane: wektor e z {0, 1}^n o wadze Hamminga
dokładnie t, dla którego H*e = s.

H jest losowa i ma pełny rząd, więc opisuje losowy kod binarny [n, k].
Domyślnie k = n/2, a t to waga z granicy Gilberta-Varshamova: największe t,
dla którego kula o promieniu t ma co najwyżej 2^r elementów. Dla takiej wagi
problem jest najtrudniejszy, a poza ukrytym rozwiązaniem istnieje średnio mniej
niż jedno dodatkowe (dlatego verify akceptuje każde poprawne e).
"""

from __future__ import annotations

from math import comb

import numpy as np

from pqcbench.core import Instance, Problem, register_problem


def gv_weight(n: int, k: int) -> int:
    """Największe t >= 1, dla którego sum_{i<=t} C(n, i) <= 2^(n-k) (co najmniej 1)."""
    t, ball = 0, 1
    while t < n and ball + comb(n, t + 1) <= 2 ** (n - k):
        t += 1
        ball += comb(n, t)
    return max(t, 1)


def rank_gf2(M: np.ndarray) -> int:
    """Rząd macierzy nad GF(2) (eliminacja Gaussa na kopii)."""
    M = np.array(M, dtype=np.uint8)
    rank = 0
    for col in range(M.shape[1]):
        if rank == M.shape[0]:
            break
        pivots = np.flatnonzero(M[rank:, col])
        if pivots.size == 0:
            continue
        pivot = rank + int(pivots[0])
        M[[rank, pivot]] = M[[pivot, rank]]
        others = np.flatnonzero(M[:, col])
        M[others[others != rank]] ^= M[rank]
        rank += 1
    return rank


@register_problem
class SyndromeDecoding(Problem):
    name = "sd"
    size_param = "n"

    def generate(self, params: dict, seed: int) -> Instance:
        n = int(params["n"])
        k = int(params.get("k", n // 2))
        if not 1 <= k < n:
            raise ValueError(f"k musi spełniać 1 <= k < n, dostałem k={k}, n={n}")
        t = int(params.get("t", gv_weight(n, k)))
        if not 1 <= t <= n:
            raise ValueError(f"t musi spełniać 1 <= t <= n, dostałem t={t}, n={n}")
        rng = np.random.default_rng(seed)

        r = n - k
        while True:  # losowa macierz r x n prawie zawsze ma pełny rząd
            H = rng.integers(0, 2, size=(r, n), dtype=np.int64)
            if rank_gf2(H) == r:
                break
        e = np.zeros(n, dtype=np.int64)
        e[rng.choice(n, size=t, replace=False)] = 1

        return Instance(
            problem=self.name,
            params={"n": n, "k": k, "t": t},
            data={"H": H, "s": H @ e % 2},
            solution=e,
            seed=int(seed),
        )

    def verify(self, instance: Instance, solution) -> bool:
        """Akceptuje każde e o wadze t i syndromie s, nie tylko ukryte."""
        if solution is None:
            return False
        e = np.asarray(solution)
        if e.shape != (instance.params["n"],) or not np.issubdtype(e.dtype, np.integer):
            return False
        if np.any((e != 0) & (e != 1)) or int(e.sum()) != instance.params["t"]:
            return False
        return bool(np.array_equal(instance.data["H"] @ e % 2, instance.data["s"]))

    def shuffle(self, instance: Instance, rng: np.random.Generator) -> Instance:
        """Losowo permutuje równania (wiersze H) i pozycje kodu (kolumny H i e)."""
        H, s = instance.data["H"], instance.data["s"]
        rows = rng.permutation(H.shape[0])
        cols = rng.permutation(H.shape[1])
        return Instance(
            problem=instance.problem,
            params=dict(instance.params),
            data={"H": H[rows][:, cols], "s": s[rows]},
            solution=np.asarray(instance.solution)[cols],
            seed=instance.seed,
        )
