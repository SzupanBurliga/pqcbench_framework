"""Wspólny styl wykresów: jedna stała paleta, ten sam algorytm = ten sam kolor.

Kolor i znacznik zależą od nazwy algorytmu, a nie od jego numeru na wykresie,
więc np. BKZ-20 ma ten sam kolor w LWE i w SVP, a `sd-stern-p2` ten sam na
każdym wykresie. Paleta to kolory Okabe–Ito (rozróżnialne dla daltonistów),
a oprócz koloru serie różnią się znacznikiem.
"""

from __future__ import annotations

SURFACE = "#fcfcfb"
TEXT = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
GRID = "#e4e3df"

BLUE, SKY, GREEN, ORANGE = "#0072B2", "#56B4E9", "#009E73", "#E69F00"
VERMILLION, PINK, BLACK = "#D55E00", "#CC79A7", "#000000"
WINE, OLIVE, GRAY = "#882255", "#999933", "#7F7F7F"

#: algorytmy kratowe wspólne dla LWE i SVP (klucz = nazwa ataku bez rodziny)
LATTICE_STYLE = {
    "lll": (BLUE, "o", "LLL"),
    "bkz10": (SKY, "s", "BKZ-10"),
    "bkz20": (GREEN, "^", "BKZ-20"),
    "bkz30": (ORANGE, "D", "BKZ-30"),
    "bkz2-20": (VERMILLION, "v", "BKZ 2.0-20"),
    "bkz2-30": (PINK, "P", "BKZ 2.0-30"),
}

#: pozostałe metody: (kolor, znacznik); klucz = pełna nazwa ataku
OTHER_STYLE = {
    # LWE
    "lwe-bruteforce": (BLACK, "X"), "lwe-bdd-lll": (WINE, "<"), "lwe-bdd-bkz20": (OLIVE, ">"),
    # SVP
    "svp-enum": (BLACK, "X"), "svp-enum-bkz20": (WINE, "<"), "svp-enum-pruned": (OLIVE, ">"),
    "svp-gauss-sieve": (GRAY, "*"),
    # SD
    "sd-bruteforce": (BLACK, "X"), "sd-prange": (BLUE, "o"), "sd-lee-brickell-p1": (SKY, "s"),
    "sd-lee-brickell-p2": (GREEN, "^"), "sd-stern-p1": (ORANGE, "D"), "sd-stern-p2": (VERMILLION, "v"),
    "sd-dumer-p1": (PINK, "P"), "sd-dumer-p2": (WINE, "<"),
    # MQ
    "mq-bruteforce": (BLACK, "X"), "mq-groebner": (BLUE, "o"), "mq-groebner-slimgb": (SKY, "s"),
    "mq-groebner-brial": (GREEN, "^"), "mq-groebner-hybrid-g2": (ORANGE, "D"),
    "mq-sat-cms": (VERMILLION, "v"), "mq-sat-cnf": (PINK, "P"), "mq-fes": (WINE, "<"),
    "mq-xl": (OLIVE, ">"),
}
#: rezerwa dla metod spoza słowników (kolejne wolne kolory)
FALLBACK = [(GRAY, "h"), (OLIVE, "p"), (WINE, "H"), (SKY, "d")]

#: styl linii wg problemu (porównanie LWE i SVP)
PROBLEM_LINESTYLE = {"lwe": "-", "svp": (0, (5, 2.5))}

AXIS_LABEL = {
    "lwe": "secret dimension n",
    "svp": "lattice dimension n",
    "sd": "code length n",
    "mq": "number of variables n",
}

#: angielskie nazwy jednostek licznika operacji (wykresy są po angielsku);
#: jednostka spoza słownika trafia na wykres bez zmian
OPS_UNIT_EN = {
    "sprawdzeni kandydaci": "candidates checked",
    "zamiany wektorów w LLL": "LLL swaps",
    "węzły enumeracji w BKZ": "BKZ enumeration nodes",
    "węzły enumeracji": "enumeration nodes",
    "węzły enumeracji (z BKZ)": "enumeration nodes incl. BKZ",
    "wielomiany w bazie Gröbnera": "Gröbner basis polynomials",
    "iteracje ISD": "ISD iterations",
    "klauzule w instancji SAT": "clauses in the SAT instance",
    "przebadane zgadnięcia": "guesses tried",
    "redukcje par wektorów": "pair reductions (sieve)",
    "operacje wierszowe w eliminacji": "row operations in elimination",
}


def algorithm_key(attack: str) -> str | None:
    """'lwe-primal-bkz2-20' / 'svp-bkz2-20' -> 'bkz2-20'; inne metody -> None."""
    for prefix in ("lwe-primal-", "svp-"):
        if attack.startswith(prefix) and attack[len(prefix):] in LATTICE_STYLE:
            return attack[len(prefix):]
    return None


def style_for(attack: str) -> tuple[str, str]:
    """(kolor, znacznik) metody; stałe dla danej nazwy."""
    key = algorithm_key(attack)
    if key:
        return LATTICE_STYLE[key][:2]
    if attack in OTHER_STYLE:
        return OTHER_STYLE[attack]
    return FALLBACK[sum(map(ord, attack)) % len(FALLBACK)]


def pretty(attack: str) -> str:
    """Nazwa do legendy: nazwa ataku (zachowujemy zapis z `list`)."""
    return attack
