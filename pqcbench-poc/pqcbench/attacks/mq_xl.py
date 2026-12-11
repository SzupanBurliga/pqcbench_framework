"""Algorytm XL (eXtended Linearization) dla MQ nad GF(2).

Dla stopnia D = 2, 3, ...:
  1. mnożymy każde równanie f_k(x) = b_k przez wszystkie jednomiany
     bezkwadratowe stopnia <= D - 2 (nad GF(2) x_i^2 = x_i, więc iloczyn
     zostaje jednomianem bezkwadratowym),
  2. traktujemy każdy jednomian stopnia <= D jak osobną niewiadomą
     (linearyzacja) i dostajemy układ liniowy z macierzą bitową
     (wiersze: równania, kolumny: jednomiany, od najwyższego stopnia),
  3. eliminujemy Gaussa (w przód) na macierzy zapakowanej w słowa uint64,
  4. wiersze, których pierwsza niezerowa kolumna ma stopień <= 1, to równania
     liniowe na zmienne x_i; jeśli zostaje co najwyżej MAX_FREE zmiennych
     wolnych, sprawdzamy wszystkie ich przypisania na pełnym układzie.

Gdy macierz nie mieści się w limicie pamięci (MAX_BYTES), atak kończy się
porażką (None) zamiast zabicia procesu. Dla układów kwadratowych (m = n) XL
potrzebuje stopnia rzędu n, więc jest użyteczny głównie dla układów
nadokreślonych (np. mratio=200).

Tylko q = 2 (dla innych q atak zgłasza błąd). Licznik: wykonane operacje
wierszowe (XOR jednego wiersza macierzy z drugim) w eliminacji.
"""

from __future__ import annotations

from itertools import combinations

import numpy as np

from pqcbench.attacks.mq_bruteforce import evaluate_block
from pqcbench.core import Attack, Instance, OpCounter, register_attack

#: limit pamięci macierzy XL
MAX_BYTES = 2 << 30
#: ile zmiennych wolnych po eliminacji przeszukujemy wyczerpująco
MAX_FREE = 12
#: dla większych n maski jednomianów nie mieszczą się w int64
MAX_VARS = 62


def monomials(n: int, degree: int) -> np.ndarray:
    """Maski bitowe wszystkich jednomianów bezkwadratowych stopnia dokładnie `degree`."""
    if degree == 0:
        return np.zeros(1, dtype=np.int64)
    masks = [sum(1 << i for i in combo) for combo in combinations(range(n), degree)]
    return np.array(masks, dtype=np.int64)


def equation_terms(Q: np.ndarray, L: np.ndarray, b: np.ndarray, k: int) -> np.ndarray:
    """Maski jednomianów równania f_k - b_k (nad GF(2): x_i^2 = x_i)."""
    n = L.shape[1]
    terms = [(1 << i) | (1 << j) for i in range(n) for j in range(i + 1, n) if Q[k, i, j] % 2]
    terms += [1 << i for i in range(n) if (L[k, i] ^ Q[k, i, i]) % 2]
    if b[k] % 2:
        terms.append(0)
    return np.array(terms, dtype=np.int64)


def build_matrix(Q, L, b, degree: int, n: int):
    """Macierz XL jako tablica uint64 (wiersze x słowa) i liczba kolumn; None, gdy za duża."""
    columns = np.concatenate([monomials(n, d) for d in range(degree, -1, -1)])
    multipliers = np.concatenate([monomials(n, d) for d in range(degree - 1)])
    m = L.shape[0]
    ncols = columns.size
    words = -(-ncols // 64)
    rows = m * multipliers.size
    if rows * words * 8 > MAX_BYTES:
        return None
    order = np.argsort(columns)
    sorted_columns = columns[order]

    matrix = np.zeros((rows, words), dtype=np.uint64)
    chunk = max(1, (1 << 26) // max(ncols, 1))
    row = 0
    for k in range(m):
        terms = equation_terms(Q, L, b, k)
        for start in range(0, multipliers.size, chunk):
            block = multipliers[start : start + chunk]
            masks = block[:, None] | terms[None, :]          # (chunk, terms)
            cols = order[np.searchsorted(sorted_columns, masks)]
            flat = (np.arange(block.size)[:, None] * (words * 64) + cols).ravel()
            unique, counts = np.unique(flat, return_counts=True)
            dense = np.zeros(block.size * words * 64, dtype=np.uint8)
            dense[unique[counts % 2 == 1]] = 1                # powtórzenia się skracają (GF(2))
            packed = np.packbits(dense.reshape(block.size, words * 64), axis=1, bitorder="little")
            matrix[row : row + block.size] = packed.view(np.uint64)
            row += block.size
    return matrix, ncols


def eliminate(matrix: np.ndarray, ncols: int, ops: OpCounter) -> int:
    """Eliminacja Gaussa w przód (w miejscu). Zwraca rząd; wiersze 0..rząd-1 są schodkowe."""
    rows = matrix.shape[0]
    rank = 0
    for col in range(ncols):
        if rank == rows:
            break
        word, bit = col >> 6, np.uint64(col & 63)
        column = (matrix[rank:, word] >> bit) & np.uint64(1)
        hits = np.flatnonzero(column)
        if hits.size == 0:
            continue
        pivot = rank + int(hits[0])
        if pivot != rank:
            matrix[[rank, pivot]] = matrix[[pivot, rank]]
            hits = np.flatnonzero((matrix[rank:, word] >> bit) & np.uint64(1))
        below = rank + hits[hits > 0]
        if below.size:
            matrix[below] ^= matrix[rank]
            ops.add(int(below.size))
        rank += 1
    return rank


def linear_part(matrix: np.ndarray, ncols: int, rank: int, n: int) -> np.ndarray:
    """Równania liniowe (wiersze (n+1) bitów: x_0..x_{n-1}, stała) z wierszy schodkowych."""
    start = ncols - (n + 1)
    bits = np.unpackbits(matrix[:rank].view(np.uint8), axis=1, bitorder="little")[:, :ncols]
    rows = np.flatnonzero(~bits[:, :start].any(axis=1))   # wiersze bez jednomianów stopnia >= 2
    return bits[rows, start:]


def solve_linear(system: np.ndarray, n: int):
    """Rozwiązania układu liniowego nad GF(2) (kolumny: n zmiennych i stała).

    Zwraca (rozwiązanie szczególne, baza jądra) albo None, gdy układ jest sprzeczny.
    """
    M = system.copy()
    pivots: list[int] = []
    row = 0
    for col in range(n):
        hits = np.flatnonzero(M[row:, col])
        if hits.size == 0:
            continue
        pivot = row + int(hits[0])
        M[[row, pivot]] = M[[pivot, row]]
        for other in np.flatnonzero(M[:, col]):
            if other != row:
                M[other] ^= M[row]
        pivots.append(col)
        row += 1
        if row == M.shape[0]:
            break
    if M[row:, n].any():
        return None
    particular = np.zeros(n, dtype=np.uint8)
    for r, col in enumerate(pivots):
        particular[col] = M[r, n]
    free = [c for c in range(n) if c not in set(pivots)]
    kernel = []
    for f in free:
        vector = np.zeros(n, dtype=np.uint8)
        vector[f] = 1
        for r, col in enumerate(pivots):
            vector[col] = M[r, f]
        kernel.append(vector)
    return particular, kernel


@register_attack
class MqXL(Attack):
    name = "mq-xl"
    problem = "mq"
    ops_unit = "operacje wierszowe w eliminacji"

    def run(self, instance: Instance, ops: OpCounter):
        if instance.params["q"] != 2:
            raise ValueError("mq-xl działa tylko dla q = 2")
        Q, L, b = instance.data["Q"], instance.data["L"], instance.data["b"]
        n = L.shape[1]
        if n > MAX_VARS:
            raise ValueError(f"mq-xl: n <= {MAX_VARS}")

        for degree in range(2, n + 1):
            built = build_matrix(Q, L, b, degree, n)
            if built is None:
                return None                      # macierz za duża na limit pamięci
            matrix, ncols = built
            rank = eliminate(matrix, ncols, ops)
            solved = solve_linear(linear_part(matrix, ncols, rank, n), n)
            del matrix
            if solved is None:
                continue
            particular, kernel = solved
            if len(kernel) > MAX_FREE:
                continue
            # wszystkie przypisania zmiennych wolnych, sprawdzone na pełnym układzie
            coefficients = (np.arange(1 << len(kernel))[:, None] >> np.arange(len(kernel))) & 1
            candidates = (particular[None, :] + (coefficients @ np.array(kernel, dtype=np.int64).reshape(len(kernel), n))) % 2
            values = evaluate_block(Q, L, candidates.astype(np.int64), 2)
            good = np.flatnonzero(np.all(values == b[None, :] % 2, axis=1))
            if good.size:
                return candidates[good[0]].astype(np.int64)
        return None
