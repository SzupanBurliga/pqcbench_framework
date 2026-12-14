"""Domyślne ścieżki zapisu wyników.

Liczone względem katalogu `pqcbench-poc/` (obok pakietu), a nie bieżącego
katalogu, więc wyniki nie lądują w przypadkowych miejscach.
"""

from __future__ import annotations

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
#: katalog na wszystkie wyniki: wyniki/<problem>, wyniki/porownanie, wyniki/interaktywne
WYNIKI_DIR = PROJECT_DIR / "wyniki"


def default_out(problem: str) -> Path:
    """wyniki/<problem>, np. wyniki/lwe"""
    return WYNIKI_DIR / problem


def comparison_out() -> Path:
    """wyniki/porownanie: raport z kilku rodzin"""
    return WYNIKI_DIR / "porownanie"


def interactive_root() -> Path:
    """wyniki/interaktywne: tryb interaktywny (nie trafia do repo)"""
    return WYNIKI_DIR / "interaktywne"
