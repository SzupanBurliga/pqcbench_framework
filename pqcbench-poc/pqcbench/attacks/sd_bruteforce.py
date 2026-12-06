"""Atak wyczerpujący na SD: sprawdza wszystkie wektory e o wadze t.

Punkt odniesienia dla metod ISD. Złożoność C(n, t).
"""

from __future__ import annotations

from itertools import chain, combinations, islice

import numpy as np

from pqcbench.core import Attack, Instance, OpCounter, register_attack

CHUNK = 1 << 14  # liczba kandydatów sprawdzanych jednym wywołaniem numpy


def pack_columns(M: np.ndarray) -> np.ndarray:
    """Kolumny macierzy binarnej jako słowa uint64: wynik ma kształt (kolumny, słowa)."""
    padded = np.zeros((M.shape[1], -(-M.shape[0] // 64) * 64), dtype=np.uint8)
    padded[:, : M.shape[0]] = M.T
    return np.packbits(padded, axis=1).view(np.uint64)


@register_attack
class SdBruteForce(Attack):
    name = "sd-bruteforce"
    problem = "sd"
    ops_unit = "sprawdzeni kandydaci"

    def run(self, instance: Instance, ops: OpCounter):
        H, s = instance.data["H"], instance.data["s"]
        n, t = H.shape[1], instance.params["t"]
        columns = pack_columns(H)
        target = pack_columns(s[:, None])[0]

        supports = combinations(range(n), t)
        while True:
            flat = np.fromiter(chain.from_iterable(islice(supports, CHUNK)), dtype=np.int64)
            if flat.size == 0:
                return None
            chunk = flat.reshape(-1, t)
            # syndrom kandydata = XOR kolumn H z jego nośnika
            syndromes = np.bitwise_xor.reduce(columns[chunk], axis=1)
            hits = np.flatnonzero(np.all(syndromes == target, axis=1))
            if hits.size:
                ops.add(int(hits[0]) + 1)
                e = np.zeros(n, dtype=np.int64)
                e[chunk[hits[0]]] = 1
                return e
            ops.add(len(chunk))
