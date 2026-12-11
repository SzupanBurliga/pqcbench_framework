"""Prosty interaktywny interfejs: wybierasz rodzinę i metody, a po pomiarze
od razu powstają wykresy w katalogu repozytorium.

  python -m pqcbench interactive

Wyniki trafiają do `wyniki_interaktywne/<rodzina>_<data-godzina>/`
(runs.csv, summary.csv, plot.png, resources.png).
"""

from __future__ import annotations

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
OUT_ROOT = Path(__file__).resolve().parent.parent / "wyniki_interaktywne"


def ask(prompt: str, default: str = "", input_fn=input) -> str:
    answer = input_fn(f"{prompt} [{default}]: " if default else f"{prompt}: ").strip()
    return answer or default


def choose(title: str, options: list[str], multi: bool, input_fn=input) -> list[str]:
    """Numerowana lista; odpowiedź: numery (po przecinku), nazwy albo `all` (tylko multi)."""
    print(f"\n{title}")
    for i, name in enumerate(options, 1):
        print(f"  {i}) {name}")
    hint = "numery po przecinku lub 'all'" if multi else "numer"
    while True:
        raw = ask(f"Wybór ({hint})", "all" if multi else "", input_fn)
        if multi and raw.lower() == "all":
            return list(options)
        picked = []
        for token in raw.replace(" ", "").split(","):
            if token.isdigit() and 1 <= int(token) <= len(options):
                picked.append(options[int(token) - 1])
            elif token in options:
                picked.append(token)
            else:
                picked = []
                break
        if picked and (multi or len(picked) == 1):
            return list(dict.fromkeys(picked))
        print("  Niepoprawny wybór, spróbuj jeszcze raz.")


def interactive(input_fn=input, out_root: Path = OUT_ROOT) -> Path:
    from pqcbench.cli import parse_grid, report

    core.load_plugins()
    family = choose("Rodzina problemów:", sorted(core.PROBLEMS), False, input_fn)[0]
    attacks = sorted(n for n, a in core.ATTACKS.items() if a.problem == family)
    chosen = choose(f"Metody dla {family}:", attacks, True, input_fn)

    sizes = ask("Rozmiary n (po przecinku)", DEFAULT_GRID.get(family, "10,20"), input_fn)
    grid = parse_grid([f"n={sizes}"] + (["mratio=200"] if family == "mq" else []))
    instances = int(ask("Liczba instancji", "2", input_fn))
    repetitions = int(ask("Liczba powtórzeń", "2", input_fn))
    timeout = float(ask("Limit czasu jednego uruchomienia [s]", "30", input_fn))

    out = out_root / f"{family}_{datetime.now():%Y%m%d_%H%M%S}"
    runs_csv = out / "runs.csv"
    writer = RunWriter(runs_csv)

    def on_row(row: dict) -> None:
        writer.write(row)
        outcome = "sukces" if row["success"] else row["status"] if row["status"] != "ok" else "porażka"
        t = "-" if row["wall_time_s"] is None else f"{row['wall_time_s']:.3f} s"
        print(f"{row['attack']:<22} n={row['size']:<4} inst={row['instance']} "
              f"powt={row['repetition']}  {outcome:<8} {t}", flush=True)

    print(f"\nStart: {family}, metody: {', '.join(chosen)}\nWyniki: {out}\n")
    run_experiment(family, chosen, grid, instances=instances, repetitions=repetitions,
                   timeout=timeout, seed=1, on_row=on_row)
    print()
    report(runs_csv)
    print(f"\nGotowe. Wykresy i wyniki są w: {out}")
    return out
