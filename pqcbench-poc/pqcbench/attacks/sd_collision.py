"""Wspólny rdzeń ataków ISD z kolizjami (Stern, Dumer), czysty numpy.

Jedna iteracja:
  1. losowa permutacja kolumn H; pierwsze `npiv` kolumn to pozycje J, na
     których eliminacją Gaussa–Jordana robimy macierz jednostkową,
  2. pozostałe kolumny to zbiór informacyjny I; zakładamy, że wektor błędu ma
     w I dokładnie 2p jedynek, po p w każdej połowie I1, I2,
  3. okno kolizji: `ell` wierszy zredukowanej macierzy, na których błąd z J
     ma być zerem; wtedy suma kolumn podzbiorów A (z I1) i B (z I2) musi dać
     syndrom na tych `ell` bitach: tablica (sortowanie + wyszukiwanie binarne)
     znajduje takie pary A, B bez sprawdzania wszystkich par,
  4. dla każdej kolizji liczymy resztę błędu e_J = s' + suma kolumn i
     sprawdzamy, czy ma wagę t - 2p.

Stern: npiv = r (całe J), I ma k pozycji, okno to pierwsze `ell` wierszy.
Dumer: npiv = r - ell, więc I jest rozszerzony do k + ell pozycji, a okno to
`ell` ostatnich wierszy (zerowych na J), więc nie zakładamy niczego o błędzie
w J poza wagą.

Licznik operacji tak jak w pozostałych ISD (`sd_isd.py`): liczba losowań
zbioru pozycji, także tych odrzuconych, bo macierz była osobliwa.
"""

from __future__ import annotations

import zlib
from functools import lru_cache
from itertools import combinations
from math import ceil, comb, log2

import numpy as np

from pqcbench.core import Attack, Instance, OpCounter


@lru_cache(maxsize=64)
def subsets(size: int, p: int) -> np.ndarray:
    """Wszystkie p-elementowe podzbiory {0..size-1} jako tablica (liczba, p)."""
    if p == 0:
        return np.zeros((1, 0), dtype=np.int64)
    return np.fromiter((x for c in combinations(range(size), p) for x in c),
                       dtype=np.int64).reshape(-1, p)


def default_ell(half: int, p: int, limit: int) -> int:
    """ell ~ log2 C(half, p): tyle bitów, by kolizji było mniej więcej tyle co podzbiorów."""
    return max(1, min(limit, ceil(log2(max(comb(half, p), 2)))))


def row_reduce(M: np.ndarray, npiv: int) -> bool:
    """Gauss–Jordan w miejscu: pierwsze npiv kolumn staje się macierzą jednostkową.

    Zwraca False, gdy te kolumny są liniowo zależne (macierz osobliwa).
    """
    for c in range(npiv):
        pivots = np.flatnonzero(M[c:, c])
        if pivots.size == 0:
            return False
        pivot = c + int(pivots[0])
        if pivot != c:
            M[[c, pivot]] = M[[pivot, c]]
        rows = np.flatnonzero(M[:, c])
        rows = rows[rows != c]
        M[rows] ^= M[c]
    return True


def pack_words(bits: np.ndarray) -> np.ndarray:
    """Kolumny macierzy bitowej (ell x c) jako liczby: kolumna j -> sum_i bits[i, j] << i."""
    weights = np.left_shift(np.uint64(1), np.arange(bits.shape[0], dtype=np.uint64))
    return (bits.astype(np.uint64) * weights[:, None]).sum(axis=0, dtype=np.uint64)


def matches(left: np.ndarray, right: np.ndarray):
    """Pary indeksów (i, j) z left[i] == right[j]."""
    order = np.argsort(left, kind="stable")
    sorted_left = left[order]
    lo = np.searchsorted(sorted_left, right, side="left")
    hi = np.searchsorted(sorted_left, right, side="right")
    counts = hi - lo
    js = np.flatnonzero(counts)
    if js.size == 0:
        return np.empty(0, dtype=np.int64), np.empty(0, dtype=np.int64)
    reps = counts[js]
    j = np.repeat(js, reps)
    offset = np.arange(reps.sum()) - np.repeat(np.cumsum(reps) - reps, reps)
    i = order[np.repeat(lo[js], reps) + offset]
    return i, j


def collision_decode(H: np.ndarray, s: np.ndarray, t: int, p: int, extended: bool,
                     ops: OpCounter, ell: int | None = None) -> np.ndarray:
    """Szuka e o wadze t z H*e = s; po każdym losowaniu zbioru pozycji liczy ops."""
    r, n = H.shape
    p = min(p, t // 2)  # w I nie może być więcej błędów niż t
    rng = np.random.default_rng(zlib.crc32(H.astype(np.uint8).tobytes() + s.astype(np.uint8).tobytes()))
    augmented = np.concatenate([H, s[:, None]], axis=1).astype(np.uint8)

    k = n - r
    if extended:
        # I ma k + ell pozycji, więc ell musi się mieścić w r - 1 wierszach
        half_size = (k + 1) // 2
        window = ell if ell is not None else default_ell(half_size, p, min(62, r - 1))
        npiv = r - window
    else:
        window = ell if ell is not None else default_ell(k // 2, p, min(62, r))
        npiv = r

    while True:
        ops.add(1)
        perm = rng.permutation(n)
        M = augmented[:, np.append(perm, n)]
        if not row_reduce(M, npiv):
            continue
        info = perm[npiv:]
        ninfo = info.size
        Q = M[:, npiv:n]                        # r x ninfo
        syndrome = M[:, n]                      # r
        rows = slice(0, window) if not extended else slice(npiv, r)
        half = ninfo // 2
        subs1, subs2 = subsets(half, p), subsets(ninfo - half, p)
        if subs1.shape[0] == 0 or subs2.shape[0] == 0:
            continue

        words = pack_words(Q[rows])
        target = pack_words(syndrome[rows][:, None])[0]
        keys1 = np.bitwise_xor.reduce(words[:half][subs1], axis=1)
        keys2 = np.bitwise_xor.reduce(words[half:][subs2], axis=1)
        i, j = matches(keys1, keys2 ^ target)
        if i.size == 0:
            continue

        Qt = Q.T                                # kolumny jako wiersze
        for start in range(0, i.size, 1 << 14):
            ci, cj = i[start:start + (1 << 14)], j[start:start + (1 << 14)]
            total = syndrome.copy()[None, :] ^ np.bitwise_xor.reduce(Qt[subs1[ci]], axis=1) \
                ^ np.bitwise_xor.reduce(Qt[half + subs2[cj]], axis=1)
            weights = total[:, :npiv].sum(axis=1)
            good = np.flatnonzero(weights == t - 2 * p)
            for g in good:
                e = np.zeros(n, dtype=np.int64)
                e[perm[:npiv]] = total[g, :npiv]
                e[info[subs1[ci[g]]]] = 1
                e[info[half + subs2[cj[g]]]] = 1
                if e.sum() == t and np.array_equal(H.astype(np.int64) @ e % 2, s % 2):
                    return e


class _SdCollision(Attack):
    problem = "sd"
    ops_unit = "iteracje ISD"
    #: liczba błędów w każdej z dwóch połówek zbioru informacyjnego
    p = 1
    extended = False

    def run(self, instance: Instance, ops: OpCounter):
        return collision_decode(instance.data["H"], instance.data["s"], instance.params["t"],
                                self.p, self.extended, ops)
