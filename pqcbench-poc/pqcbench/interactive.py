"""Interaktywny interfejs w terminalu: wybierasz rodzinę i metody, a po pomiarze
od razu powstają wykresy w katalogu repozytorium.

  python -m pqcbench interactive

Sterowanie:
  rodzina           jeden klawisz (np. 2): od razu przechodzi dalej
  metody            klawisze przełączają zaznaczenie, `a` wszystkie, `n` żadna,
                    Enter zatwierdza
  parametry         wpisz wartość i Enter (sam Enter = wartość domyślna)

Wyniki trafiają do `wyniki_interaktywne/<rodzina>_<data-godzina>/`
(runs.csv, summary.csv, plot.png, resources.png, figures/, summary_all.md).
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

from pqcbench import core
from pqcbench.results import RunWriter
from pqcbench.runner import run_experiment

#: propozycje rozmiarów, które kończą się w minutę-dwie
DEFAULT_GRID = {
    "lwe": "10,15,20,25,30",
    "svp": "18,22,26,30,34",
    "sd": "40,60,80,100",
    "mq": "10,12,14,16,18",
}
FAMILY_DESCRIPTION = {
    "lwe": "Learning With Errors: atak na kratach, przeszukiwanie",
    "mq": "Układy równań kwadratowych: Gröbner, SAT, FES, XL",
    "sd": "Dekodowanie syndromu: ISD (Prange, Lee–Brickell, Stern, Dumer)",
    "svp": "Najkrótszy wektor kraty: LLL, BKZ, enumeracja, sito",
}
OUT_ROOT = Path(__file__).resolve().parent.parent / "wyniki_interaktywne"
#: klawisze przełączające metody (bez a, n, q: mają osobne znaczenie)
TOGGLE_KEYS = "1234567890bcdefghijklmoprstuvwxyz"

_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ


def paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _COLOR else text


def bold(t): return paint(t, "1")
def dim(t): return paint(t, "2")
def cyan(t): return paint(t, "1;36")
def green(t): return paint(t, "1;32")
def yellow(t): return paint(t, "1;33")
def red(t): return paint(t, "1;31")


def clear() -> None:
    if _COLOR:
        print("\033[2J\033[H", end="")
    else:
        print()


def read_key() -> str:
    """Jeden klawisz bez Entera (terminal); poza terminalem czyta znak z wejścia."""
    if not sys.stdin.isatty():
        return sys.stdin.read(1) or "\x03"
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        return sys.stdin.read(1)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def banner(step: str = "") -> None:
    clear()
    line = "═" * 62
    print(cyan(line))
    print(cyan("  pqcbench") + bold("  ·  benchmark metod kryptoanalizy postkwantowej"))
    print(cyan(line))
    print(dim("  Sam wybierasz, co chcesz sprawdzić: rodzinę problemów i metody.\n"
              "  Po pomiarze wykresy powstaną od razu w katalogu repozytorium.\n"
              "  Ctrl-C kończy w dowolnym momencie."))
    if step:
        print("\n" + yellow(f"  {step}"))
    print()


def choose_family(key_fn) -> str:
    families = sorted(core.PROBLEMS)
    banner("Krok 1/3: wybierz rodzinę problemów (naciśnij numer, bez Entera)")
    for i, name in enumerate(families, 1):
        count = sum(1 for a in core.ATTACKS.values() if a.problem == name)
        print(f"  {green(str(i))}  {bold(name.upper()):<14} {FAMILY_DESCRIPTION.get(name, '')} "
              f"{dim(f'({count} metod)')}")
    while True:
        key = key_fn()
        if key in ("\x03", "\x04"):
            raise KeyboardInterrupt
        if key.isdigit() and 1 <= int(key) <= len(families):
            return families[int(key) - 1]


def choose_attacks(family: str, key_fn) -> list[str]:
    attacks = sorted(n for n, a in core.ATTACKS.items() if a.problem == family)
    keys = TOGGLE_KEYS[: len(attacks)]
    selected = set(attacks)  # domyślnie wszystkie
    message = ""
    while True:
        banner(f"Krok 2/3: wybierz metody dla {family.upper()}")
        print(dim("  Klawisz przełącza zaznaczenie · a = wszystkie · n = żadna · Enter = dalej\n"))
        for key, name in zip(keys, attacks):
            mark = green("[x]") if name in selected else dim("[ ]")
            print(f"  {green(key)}  {mark} {name:<24} {dim(core.ATTACKS[name].ops_unit)}")
        if message:
            print("\n  " + red(message))
        k = key_fn()
        message = ""
        if k in ("\x03", "\x04"):
            raise KeyboardInterrupt
        if k in ("\r", "\n"):
            if selected:
                return [a for a in attacks if a in selected]
            message = "Zaznacz co najmniej jedną metodę."
        elif k.lower() == "a":
            selected = set(attacks)
        elif k.lower() == "n":
            selected = set()
        elif k.lower() in keys:
            name = attacks[keys.index(k.lower())]
            selected ^= {name}


def ask(prompt: str, default: str, line_fn) -> str:
    answer = line_fn(f"  {prompt} {dim(f'[{default}]')}: ").strip()
    return answer or default


def ask_number(prompt: str, default: str, line_fn, cast=int):
    while True:
        try:
            value = cast(ask(prompt, default, line_fn))
            if value > 0:
                return value
        except ValueError:
            pass
        print("  " + red("Podaj liczbę większą od zera."))


def interactive(key_fn=read_key, line_fn=input, out_root: Path = OUT_ROOT) -> Path:
    from pqcbench.cli import parse_grid, report

    core.load_plugins()
    family = choose_family(key_fn)
    chosen = choose_attacks(family, key_fn)

    banner("Krok 3/3: parametry pomiaru (wpisz wartość i Enter; sam Enter = domyślna)")
    print(f"  Rodzina: {bold(family.upper())}   Metody: {', '.join(chosen)}\n")
    while True:
        sizes = ask("Rozmiary n, po przecinku", DEFAULT_GRID.get(family, "10,20"), line_fn)
        try:
            grid = parse_grid([f"n={sizes}"] + (["mratio=200"] if family == "mq" else []))
            break
        except (SystemExit, ValueError):
            print("  " + red("Podaj liczby całkowite po przecinku, np. 10,20,30."))
    instances = ask_number("Liczba instancji         ", "2", line_fn)
    repetitions = ask_number("Liczba powtórzeń         ", "2", line_fn)
    timeout = ask_number("Limit jednego uruchomienia [s]", "30", line_fn, float)

    out = out_root / f"{family}_{datetime.now():%Y%m%d_%H%M%S}"
    runs_csv = out / "runs.csv"
    writer = RunWriter(runs_csv)
    total = len(chosen) * len(grid) * instances * repetitions
    print(f"\n  Do wykonania: {bold(str(total))} uruchomień. Wyniki: {out}")
    line_fn(dim("  Naciśnij Enter, aby zacząć... "))

    banner(f"Pomiar: {family.upper()}")
    done = 0

    def on_row(row: dict) -> None:
        nonlocal done
        writer.write(row)
        done += 1
        if row["success"]:
            outcome = green("sukces ")
        elif row["status"] == "ok":
            outcome = yellow("porażka")
        else:
            outcome = red(f"{row['status']:<7}")
        t = "-" if row["wall_time_s"] is None else f"{row['wall_time_s']:.3f} s"
        print(f"  [{done:>{len(str(total))}}/{total}] {row['attack']:<24} n={row['size']:<4} "
              f"inst={row['instance']} powt={row['repetition']}  {outcome} {t}", flush=True)

    run_experiment(family, chosen, grid, instances=instances, repetitions=repetitions,
                   timeout=timeout, seed=1, on_row=on_row)
    print()
    report(runs_csv)
    print("\n" + green("  Gotowe!") + f" Wykresy i wyniki są w: {bold(str(out))}")
    print(dim(f"  Wykresy: {out / 'figures'}   Tabela: {out / 'summary_all.md'}"))
    return out
