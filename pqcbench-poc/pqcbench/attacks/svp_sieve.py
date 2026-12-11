"""Sito Gaussa (Micciancio–Voulgaris) na SVP, własna implementacja w numpy.

Algorytm trzyma listę L wektorów kraty, które są parami zredukowane
(||w ± w'|| >= max(||w||, ||w'||)), oraz stos wektorów czekających na
przetworzenie. Nowy wektor v:

  1. redukujemy go względem L: dopóki istnieje w z ||v ± w|| < ||v||,
     podstawiamy v := v ± w,
  2. jeśli v = 0 (kolizja), nic nie dodajemy,
  3. w przeciwnym razie redukujemy wektory z L względem v: każde w z
     ||w ± v|| < ||w|| wychodzi z listy i wraca na stos jako w ± v,
  4. v trafia do L.

Gdy stos jest pusty, losujemy nowy wektor próbnikiem Kleina (zaokrąglanie
losowe na bazie po LLL). Sito kończy pracę, gdy liczba kolizji przekroczy
`COLLISION_RATIO * |L| + COLLISION_MIN` (lista się nasyciła, nowe wektory
już prawie zawsze redukują się do zera). Zwraca najkrótszy wektor, jaki
kiedykolwiek widziało. Jest heurystyczne: nie gwarantuje lambda_1, ale przy
nasyceniu listy zwykle go znajduje.

Pamięć: lista rośnie wykładniczo z wymiarem (~2^(0.21 n) wektorów). Wektory
trzymamy w jednej tablicy float64 (iloczyny skalarne przez BLAS są dokładne,
bo współrzędne są całkowite i małe), a rozmiar listy ogranicza `MAX_LIST_BYTES`.
Po osiągnięciu limitu sito przerywa pracę i zwraca najkrótszy dotychczasowy
wektor, więc duże instancje kończą się porażką, a nie zabiciem procesu przez OOM.

Licznik operacji: liczba redukcji par wektorów (jedno podstawienie ±).
"""

from __future__ import annotations

import zlib

import numpy as np

from pqcbench.attacks.svp_reduction import lll_reduce
from pqcbench.problems.svp import to_numpy
from pqcbench.core import Attack, Instance, OpCounter, register_attack

#: górny limit pamięci tablicy listy wektorów
MAX_LIST_BYTES = 1 << 30
#: sito kończy się, gdy kolizje > COLLISION_RATIO * |L| + COLLISION_MIN
COLLISION_RATIO = 0.1
COLLISION_MIN = 50


class KleinSampler:
    """Losowy wektor kraty o współrzędnych ~ N(0, sigma^2) w bazie Grama–Schmidta."""

    def __init__(self, basis: np.ndarray, rng: np.random.Generator) -> None:
        self.basis = basis.astype(np.float64)
        self.rng = rng
        # B^T = Q R  =>  |R[i,i]| = ||b*_i||,  mu[j,i] = R[i,j] / R[i,i] dla i < j
        _, R = np.linalg.qr(self.basis.T)
        self.star = np.abs(np.diag(R))
        self.mu = (R / np.diag(R)[:, None]).T  # mu[j, i]
        self.sigma = float(self.star.max())

    def sample(self) -> np.ndarray:
        n = len(self.star)
        z = np.zeros(n)
        for i in range(n - 1, -1, -1):
            center = -float(z[i + 1 :] @ self.mu[i + 1 :, i])
            std = self.sigma / self.star[i]
            lo = int(np.floor(center - 6 * std))
            hi = int(np.ceil(center + 6 * std))
            if hi - lo < 1:
                z[i] = round(center)
                continue
            candidates = np.arange(lo, hi + 1)
            weights = np.exp(-((candidates - center) ** 2) / (2 * std * std))
            z[i] = self.rng.choice(candidates, p=weights / weights.sum())
        return np.rint(z @ self.basis)


def gauss_sieve(basis: np.ndarray, ops: OpCounter, rng: np.random.Generator,
                max_bytes: int = MAX_LIST_BYTES) -> np.ndarray:
    """Sito Gaussa na bazie (wiersze, po LLL). Zwraca najkrótszy znaleziony wektor."""
    n = basis.shape[1]
    sampler = KleinSampler(basis, rng)
    max_size = max(2, max_bytes // (8 * n))

    capacity = 256
    L = np.zeros((capacity, n))
    norms = np.zeros(capacity)
    size = 0
    stack = [row.astype(np.float64) for row in basis[::-1]]
    best, best_norm = None, np.inf
    collisions = 0

    while True:
        if not stack:
            stack.append(sampler.sample())
        v = stack.pop()

        # 1. redukcja v względem listy
        while size:
            dots = L[:size] @ v
            gain = 2 * np.abs(dots) - norms[:size]
            j = int(np.argmax(gain))
            if gain[j] <= 0:
                break
            v = v - np.sign(dots[j]) * L[j]
            ops.add(1)
        vn = float(v @ v)
        if vn == 0:
            collisions += 1
            if collisions > COLLISION_RATIO * size + COLLISION_MIN:
                break
            continue
        if vn < best_norm:
            best, best_norm = v.copy(), vn

        # 3. redukcja listy względem v
        if size:
            dots = L[:size] @ v
            hit = np.flatnonzero(2 * np.abs(dots) > vn)
            if hit.size:
                moved = L[hit] - np.sign(dots[hit])[:, None] * v
                ops.add(int(hit.size))
                keep = np.ones(size, dtype=bool)
                keep[hit] = False
                size = int(keep.sum())
                L[:size] = L[:keep.size][keep]
                norms[:size] = norms[:keep.size][keep]
                stack.extend(moved)

        # 4. v do listy
        if size >= max_size:
            break  # limit pamięci: kończymy z tym, co mamy
        if size == capacity:
            capacity = min(2 * capacity, max_size)
            L = np.resize(L, (capacity, n))
            norms = np.resize(norms, capacity)
        L[size] = v
        norms[size] = vn
        size += 1
        if vn < best_norm:
            best, best_norm = v.copy(), vn

    return np.rint(best).astype(np.int64)


@register_attack
class SvpGaussSieve(Attack):
    name = "svp-gauss-sieve"
    problem = "svp"
    ops_unit = "redukcje par wektorów"
    max_bytes = MAX_LIST_BYTES

    def run(self, instance: Instance, ops: OpCounter):
        B = instance.data["B"]
        basis = to_numpy(lll_reduce(B))
        # ziarno z danych: powtarzalność, a po shuffle inny przebieg
        rng = np.random.default_rng(zlib.crc32(B.tobytes()))
        return gauss_sieve(basis, ops, rng, self.max_bytes)
