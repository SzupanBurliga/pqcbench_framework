"""Wspólny pomocnik: progresywne BKZ 2.0 (fpylll.algorithms.bkz2).

BKZ 2.0 różni się od klasycznego BKZ (`fpylll.algorithms.bkz`) tym, że:
- enumeracja w blokach jest przycinana (strategie przycinania z fplll),
- bloki są wstępnie przetwarzane mniejszym BKZ (preprocessing),
- działa auto-abort (przerwanie, gdy baza przestaje się poprawiać).

Redukcja jest progresywna: rozmiar bloku rośnie od 10 co 10 do wartości
docelowej, więc każdy kolejny etap startuje z bazy już zredukowanej mniejszym
blokiem. Wheel fpylll z PyPI nie ma plików strategii, dlatego korzystamy
z własnej kopii w `pqcbench/data/` (zob. README tamże).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fpylll import BKZ, GSO, LLL, IntegerMatrix, load_strategies_json
from fpylll.algorithms.bkz2 import BKZReduction

STRATEGIES = Path(__file__).resolve().parent.parent / "data" / "bkz_strategies_default.json"
#: największy rozmiar bloku, dla którego mamy strategię przycinania
MAX_BLOCK = 45
#: maksymalna liczba pętli BKZ na jednym etapie (etapy pośrednie: połowa)
MAX_LOOPS = 8


@lru_cache(maxsize=1)
def strategies():
    return load_strategies_json(str(STRATEGIES))


def schedule(block_size: int) -> list[int]:
    """Rozmiary bloków kolejnych etapów: 10, 20, ..., block_size."""
    steps = list(range(10, block_size, 10))
    return steps + [block_size]


def bkz2_reduce(M: IntegerMatrix, block_size: int) -> int:
    """Progresywne BKZ 2.0 w miejscu (baza powinna być po LLL).

    Zwraca łączną liczbę węzłów enumeracji ze wszystkich etapów (z trace).
    """
    if block_size > MAX_BLOCK:
        raise ValueError(f"BKZ 2.0: brak strategii dla bloku {block_size} > {MAX_BLOCK}")
    nodes = 0
    for stage, size in enumerate(schedule(block_size)):
        size = min(size, M.nrows)
        last = stage == len(schedule(block_size)) - 1
        bkz = BKZReduction(M)
        params = BKZ.Param(
            block_size=size,
            strategies=strategies(),
            max_loops=MAX_LOOPS if last else MAX_LOOPS // 2,
            flags=BKZ.MAX_LOOPS | BKZ.AUTO_ABORT,
        )
        bkz(params, tracer=True)
        nodes += int(float(bkz.trace.sum("#enum")))
        if size >= M.nrows:
            break
    return nodes


def lll_in_place(M: IntegerMatrix) -> int:
    """LLL w miejscu; zwraca liczbę zamian wektorów."""
    gso = GSO.Mat(M)
    gso.update_gso()
    lll = LLL.Reduction(gso)
    lll()
    return lll.nswaps
