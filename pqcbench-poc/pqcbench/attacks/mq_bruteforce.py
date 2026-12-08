"""Atak wyczerpujący na MQ: sprawdza wszystkie wektory z GF(q)^n.

Punkt odniesienia dla pozostałych metod. Złożoność q^n. Nie wymaga Sage.
Dla każdej porcji kandydatów liczymy wszystkie iloczyny x_i x_j (i <= j)
i mnożymy je przez współczynniki układu jedną macierzą (evaluate_block).
"""

from __future__ import annotations

import numpy as np

from pqcbench.core import Attack, Instance, OpCounter, register_attack

CHUNK = 1 << 15  # liczba kandydatów sprawdzanych jednym wywołaniem numpy


def evaluate_block(Q: np.ndarray, L: np.ndarray, X: np.ndarray, q: int) -> np.ndarray:
    """F(x) mod q dla każdego wiersza X (kształt (c, n)); wynik ma kształt (c, m).

    Daje dokładnie to samo co problems.mq.evaluate: Q jest górnotrójkątna
    (z diagonalą), więc suma po parach i <= j to cały człon kwadratowy.
    """
    rows, cols = np.triu_indices(L.shape[1])
    Xf = X.astype(np.float64)
    quad = (Xf[:, rows] * Xf[:, cols]) @ Q[:, rows, cols].T.astype(np.float64)
    return np.mod(quad + Xf @ L.T.astype(np.float64), q).astype(np.int64)


@register_attack
class MqBruteForce(Attack):
    name = "mq-bruteforce"
    problem = "mq"
    ops_unit = "sprawdzeni kandydaci"

    def run(self, instance: Instance, ops: OpCounter):
        Q, L, b = instance.data["Q"], instance.data["L"], instance.data["b"]
        m, n = L.shape
        q = instance.params["q"]
        total = q**n
        powers = q ** np.arange(n, dtype=np.int64)

        for start in range(0, total, CHUNK):
            index = np.arange(start, min(start + CHUNK, total), dtype=np.int64)
            # kolejne liczby w systemie o podstawie q -> wektory z GF(q)^n
            X = (index[:, None] // powers[None, :]) % q
            match = np.all(evaluate_block(Q, L, X, q) == b[None, :], axis=1)
            hits = np.flatnonzero(match)
            if hits.size:
                ops.add(int(hits[0]) + 1)
                return X[hits[0]].astype(np.int64)
            ops.add(index.size)
        return None
