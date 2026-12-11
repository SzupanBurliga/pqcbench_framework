"""Szybkie przeszukiwanie z kodem Graya (FES, Bouillaguet i in.) dla MQ nad GF(2).

Zamiast liczyć F(x) od zera dla każdego x, przechodzimy przypisania
zmiennych "wysokich" w kolejności kodu Graya (zmienia się jedna zmienna na
krok) i aktualizujemy wartości układu pochodnymi:

- zmienne dzielimy na "niskie" (pierwsze w, w <= 14) i "wysokie" (reszta),
- równania pakujemy w słowa 64-bitowe (bit k = równanie k), więc wartość
  całego układu w punkcie to jedno słowo uint64,
- tablica QT[x] trzyma wartość układu dla wszystkich 2^w przypisań niskich
  zmiennych przy bieżącym przypisaniu wysokich; zmiana jednej wysokiej
  zmiennej g zmienia QT tylko o stały wzorzec U_g[x] (suma po podzbiorze
  współczynników przy x_g x_i), a stałą c o pochodną d_g, którą też
  aktualizujemy jednym XOR-em,
- w kroku robimy więc: QT ^= U_g, c ^= d_g, d ^= S[:, g] i porównanie QT z b.

Układ ma m równań, a słowo tylko 64 bity: filtrujemy po pierwszych 64
równaniach, a trafienia sprawdzamy na pełnym układzie.

Tylko q = 2 (dla innych q atak zgłasza błąd). Licznik: sprawdzone przypisania (jednostka "sprawdzeni kandydaci", jak w mq-bruteforce)
(2^w na krok kodu Graya).
"""

from __future__ import annotations

import numpy as np

from pqcbench.attacks.mq_bruteforce import evaluate_block
from pqcbench.core import Attack, Instance, OpCounter, register_attack

#: liczba "niskich" zmiennych przeszukiwanych wektorowo w jednym kroku
LOW_VARS = 14
WORD_BITS = 64


def subset_xor(values: np.ndarray) -> np.ndarray:
    """T[x] = XOR values[i] po bitach i ustawionych w x; długość 2^len(values)."""
    table = np.zeros(1 << len(values), dtype=np.uint64)
    for i, value in enumerate(values):
        table[1 << i : 1 << (i + 1)] = table[: 1 << i] ^ value
    return table


def pack_system(Q: np.ndarray, L: np.ndarray, b: np.ndarray, used: int):
    """Słowa uint64: S[i,j] (współczynnik x_i x_j, i != j, symetrycznie),
    A[i] (współczynnik liniowy; x_i^2 = x_i wchodzi do niego) i b."""
    n = L.shape[1]
    S = np.zeros((n, n), dtype=np.uint64)
    A = np.zeros(n, dtype=np.uint64)
    word_b = np.uint64(0)
    for k in range(used):
        upper = np.triu(Q[k] % 2, 1).astype(np.uint64)
        S |= (upper | upper.T) << np.uint64(k)
        A |= ((L[k] ^ np.diagonal(Q[k])) % 2).astype(np.uint64) << np.uint64(k)
        word_b |= np.uint64(int(b[k]) % 2) << np.uint64(k)
    return S, A, word_b


@register_attack
class MqFes(Attack):
    name = "mq-fes"
    problem = "mq"
    ops_unit = "sprawdzeni kandydaci"

    def run(self, instance: Instance, ops: OpCounter):
        if instance.params["q"] != 2:
            raise ValueError("mq-fes działa tylko dla q = 2")
        Q, L, b = instance.data["Q"], instance.data["L"], instance.data["b"]
        m, n = L.shape
        used = min(m, WORD_BITS)
        S, A, word_b = pack_system(Q, L, b, used)

        w = min(n, LOW_VARS)
        nh = n - w
        # wartość układu (bez stałej) na wszystkich przypisaniach niskich zmiennych
        QT = np.zeros(1 << w, dtype=np.uint64)
        for i in range(w):
            QT[1 << i : 1 << (i + 1)] = QT[: 1 << i] ^ A[i] ^ subset_xor(S[:i, i])
        U = [subset_xor(S[:w, w + g]) for g in range(nh)]   # zmiana QT przy zmianie x_{w+g}
        d = A[w:].copy()                                    # pochodne po wysokich zmiennych
        Shh = S[w:, w:]
        c = np.uint64(0)
        state = 0

        def hits_for(high_state: int):
            for index in np.flatnonzero(QT == (word_b ^ c)):
                x = np.array([(int(index) >> i) & 1 for i in range(w)]
                             + [(high_state >> g) & 1 for g in range(nh)], dtype=np.int64)
                if np.array_equal(evaluate_block(Q, L, x[None, :], 2)[0], b % 2):
                    return x
            return None

        found = hits_for(0)
        ops.add(1 << w)
        for i in range(1, 1 << nh):
            if found is not None:
                break
            g = (i & -i).bit_length() - 1
            state ^= 1 << g
            QT ^= U[g]
            c ^= d[g]
            d ^= Shh[:, g]
            ops.add(1 << w)
            found = hits_for(state)
        return found
