"""Ataki na SD dekodowaniem przez zbiór informacyjny (ISD, SageMath).

Jedna iteracja ISD losuje k pozycji kodu (zbiór informacyjny I) i eliminacją
Gaussa wyznacza wektor błędu przy założeniu, ile błędów trafiło do I:

sd-prange             0 błędów w I: najtańsza iteracja, najwięcej iteracji
sd-lee-brickell-p1    co najwyżej 1 błąd w I (k + 1 kandydatów na iterację)
sd-lee-brickell-p2    co najwyżej 2 błędy w I (ok. k^2/2 kandydatów na iterację)

Wszystkie używają LeeBrickellISDAlgorithm z Sage; Prange to przypadek
search_size = 0. Sage dekoduje słowo odebrane, a nie syndrom, więc najpierw
znajdujemy dowolne y z H*y = s: dla słowa kodowego c w odległości t od y
wektor e = y - c ma wagę t i syndrom s.

Metody są typu Las Vegas: powtarzają iteracje aż do skutku, więc porażka
oznacza przekroczenie limitu czasu.

Import Sage jest wymagany: bez niego moduł trafia do UNAVAILABLE.
"""

from __future__ import annotations

import zlib
from contextlib import contextmanager

import numpy as np

try:
    from sage.all import GF, LinearCode, matrix, set_random_seed, vector
except ImportError:  # modularyzowana instalacja (passagemath)
    from sage.all__sagemath_modules import GF, matrix, set_random_seed, vector
    from sage.coding.linear_code import LinearCode
from sage.coding.information_set_decoder import LeeBrickellISDAlgorithm
from sage.misc import prandom

from pqcbench.core import Attack, Instance, OpCounter, register_attack


@contextmanager
def count_iterations(ops: OpCounter):
    """Liczy iteracje ISD wewnątrz decode(), które samo ich nie zgłasza.

    Każda iteracja zaczyna się od jednego wywołania sage.misc.prandom.sample
    (decode() importuje tę funkcję przy każdym wywołaniu), więc na czas
    dekodowania podstawiamy wersję z licznikiem. Wliczają się też losowania
    odrzucone, bo wybrane k kolumn nie było odwracalne.
    """
    original = prandom.sample

    def counted(*args, **kwargs):
        ops.add(1)
        return original(*args, **kwargs)

    prandom.sample = counted
    try:
        yield
    finally:
        prandom.sample = original


def isd_decode(H_np: np.ndarray, s_np: np.ndarray, t: int, search_size: int,
               ops: OpCounter) -> np.ndarray:
    """Szuka e o wadze t z H*e = s; search_size to limit błędów w zbiorze informacyjnym."""
    # Sage losuje z ziarna systemowego; ziarno z danych daje powtarzalność,
    # a po każdym shuffle inny przebieg
    set_random_seed(zlib.crc32(H_np.tobytes() + s_np.tobytes()))

    H = matrix(GF(2), H_np.tolist())
    y = H.solve_right(vector(GF(2), s_np.tolist()))
    code = LinearCode(H.right_kernel_matrix())
    decoder = LeeBrickellISDAlgorithm(code, (t, t), search_size=min(search_size, t))
    with count_iterations(ops):
        codeword = decoder.decode(y)
    return np.array([int(x) for x in y - codeword], dtype=np.int64)


# Pierwsze dekodowanie w procesie kosztuje ok. 20 ms i 6 MB, bo Sage dopiero
# wtedy doładowuje moduły. Robimy je przy imporcie (kod [3, 1], jeden błąd),
# żeby ten stały koszt nie wchodził do pomiaru małych instancji.
isd_decode(np.array([[1, 1, 0], [0, 1, 1]]), np.array([1, 0]), 1, 1, OpCounter())


class _SdISD(Attack):
    problem = "sd"
    ops_unit = "iteracje ISD"
    #: największa liczba błędów dopuszczana w zbiorze informacyjnym
    search_size = 0

    def run(self, instance: Instance, ops: OpCounter):
        return isd_decode(instance.data["H"], instance.data["s"], instance.params["t"],
                          self.search_size, ops)


@register_attack
class SdPrange(_SdISD):
    name = "sd-prange"
    search_size = 0


@register_attack
class SdLeeBrickellP1(_SdISD):
    name = "sd-lee-brickell-p1"
    search_size = 1


@register_attack
class SdLeeBrickellP2(_SdISD):
    name = "sd-lee-brickell-p2"
    search_size = 2
