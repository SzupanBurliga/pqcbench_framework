"""Interfejs wiersza poleceń.

  python -m pqcbench list
  python -m pqcbench run --problem lwe --grid n=6,8,10 --attacks lwe-bruteforce
  python -m pqcbench run-config experiments/lwe.json --jobs 4      # -> wyniki/lwe
  python -m pqcbench report wyniki/lwe/runs.csv                    # wykresy obok runs.csv
  python -m pqcbench report wyniki/lwe/runs.csv wyniki/svp/runs.csv  # -> wyniki/porownanie

Bez --out wyniki trafiają do wyniki/<problem> w katalogu pqcbench-poc/
(niezależnie od bieżącego katalogu).
"""

from __future__ import annotations

import argparse
from pathlib import Path

from pqcbench import core
from pqcbench.config import groups_of, load_config
from pqcbench.estimate import estimate
from pqcbench.meta import write_meta
from pqcbench.paths import comparison_out, default_out
from pqcbench.plots import full_report
from pqcbench.results import RunWriter, plot, plot_resources, summarize
from pqcbench.runner import load_done, run_experiment


def parse_grid(items: list[str]) -> dict[str, list[int]]:
    """["n=6,8,10", "q=97"] -> {"n": [6, 8, 10], "q": [97]}"""
    grid: dict[str, list[int]] = {}
    for item in items:
        key, _, values = item.partition("=")
        if not key or not values:
            raise SystemExit(f"Niepoprawny parametr '{item}'. Oczekiwany format: n=6,8,10")
        grid[key.strip()] = [int(v) for v in values.split(",")]
    return grid


def cmd_list(_args) -> int:
    core.load_plugins()
    print("Problemy:")
    for name in sorted(core.PROBLEMS):
        print(f"  {name}")
    print("Ataki:")
    for name, attack in sorted(core.ATTACKS.items()):
        print(f"  {name:<20} problem: {attack.problem:<6} licznik: {attack.ops_unit}")
    for module, reason in core.UNAVAILABLE.items():
        print(f"Niedostępny moduł {module}: {reason}")
    return 0


def report(runs_csv: Path, extra_figures: bool = True, cross_dir: Path | None = None) -> None:
    """summary.csv, plot.png i resources.png obok runs.csv; potem wykresy porównawcze."""
    summary = summarize(runs_csv)
    summary_csv = runs_csv.with_name("summary.csv")
    figure = runs_csv.with_name("plot.png")
    resources = runs_csv.with_name("resources.png")
    summary.to_csv(summary_csv, index=False)
    plot(summary, figure)
    plot_resources(summary, resources)

    columns = ["attack", "size", "runs", "success_rate", "timeouts",
               "time_median_s", "cpu_median_s", "mem_peak_mean_kb", "ops_mean"]
    if summary["quality_mean"].notna().any():
        columns.append("quality_mean")
    print(summary[columns].to_string(index=False, float_format=lambda v: f"{v:.4g}"))
    print(f"\nPodsumowanie: {summary_csv}\nWykresy:      {figure}, {resources}")
    if extra_figures:
        paths = full_report([runs_csv], cross_dir or runs_csv.parent)
        print(f"Wykresy porównawcze: {runs_csv.parent / 'figures'}/ "
              f"i tabela zbiorcza {(cross_dir or runs_csv.parent) / 'summary_all.md'} ({len(paths)} plików)")


def make_on_row(writer: RunWriter):
    def on_row(row: dict) -> None:
        writer.write(row)
        time = "-" if row["wall_time_s"] is None else f"{row['wall_time_s']:.3f} s"
        outcome = "sukces" if row["success"] else row["status"] if row["status"] != "ok" else "porażka"
        print(f"{row['attack']:<22} n={row['size']:<4} inst={row['instance']} "
              f"powt={row['repetition']}  {outcome:<8} {time}", flush=True)
    return on_row


def cmd_run(args) -> int:
    core.load_plugins()
    attacks = args.attacks or sorted(
        name for name, attack in core.ATTACKS.items() if attack.problem == args.problem
    )
    out = Path(args.out) if args.out else default_out(args.problem)
    runs_csv = out / "runs.csv"
    writer = RunWriter(runs_csv)
    grid = parse_grid(args.grid)
    write_meta(out, {"command": "run", "problem": args.problem, "attacks": attacks, "grid": grid,
                     "instances": args.instances, "repetitions": args.repetitions,
                     "timeout_s": args.timeout, "seed": args.seed, "jobs": args.jobs})

    run_experiment(
        problem_name=args.problem,
        attack_names=attacks,
        grid=grid,
        instances=args.instances,
        repetitions=args.repetitions,
        timeout=args.timeout,
        seed=args.seed,
        on_row=make_on_row(writer),
        jobs=args.jobs,
        existing=[] if args.no_resume else load_done(runs_csv),
        log=lambda msg: print(msg, flush=True),
    )
    print()
    report(runs_csv)
    return 0


def cmd_run_config(args) -> int:
    core.load_plugins()
    config = load_config(args.config)
    groups = groups_of(config, pilot=args.pilot, instances=args.instances,
                       repetitions=args.repetitions, timeout=args.timeout, attacks=args.attacks)
    if not groups:
        raise SystemExit("Żadna grupa nie zawiera wybranych ataków")
    unknown = {a for g in groups for a in g.attacks} - set(core.ATTACKS)
    if unknown:
        raise SystemExit(f"Ataki niedostępne w tym środowisku: {sorted(unknown)} "
                         f"(zob. `python -m pqcbench list`)")

    out = Path(args.out) if args.out else default_out(config["problem"])
    runs_csv = out / "runs.csv"
    writer = RunWriter(runs_csv)
    seed = int(args.seed if args.seed is not None else config.get("seed", 2025))
    write_meta(out, {"command": "run-config", "config_file": str(args.config), "config": config,
                     "pilot": args.pilot, "jobs": args.jobs, "seed": seed,
                     "groups": [g.__dict__ for g in groups]})
    for group in groups:
        print(f"== grupa {group.name}: {len(group.attacks)} metod, siatka {group.grid}, "
              f"{group.instances} inst. x {group.repetitions} powt., limit {group.timeout:g} s",
              flush=True)
        run_experiment(
            problem_name=config["problem"],
            attack_names=group.attacks,
            grid=group.grid,
            instances=group.instances,
            repetitions=group.repetitions,
            timeout=group.timeout,
            seed=seed,
            on_row=make_on_row(writer),
            jobs=args.jobs,
            existing=load_done(runs_csv),
            seed_mode="params",
            abort_after_timeouts=int(config.get("abort_after_timeouts", 0)),
            stop_after_zero_sizes=int(config.get("stop_after_zero_sizes", 0)),
            log=lambda msg: print(msg, flush=True),
        )
    print()
    report(runs_csv)
    return 0


def cmd_estimate(args) -> int:
    import pandas as pd

    config = load_config(args.config)
    groups = groups_of(config)
    pilot = pd.read_csv(args.pilot_csv)
    table = estimate(groups, pilot, pilot_timeout=float(pilot["timeout_s"].iloc[0]),
                     abort_after_timeouts=int(config.get("abort_after_timeouts", 0)),
                     stop_after_zero_sizes=int(config.get("stop_after_zero_sizes", 0)),
                     jobs=args.jobs)
    print(table.to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    by_group = table.groupby("group")[["hours_expected", "hours_upper"]].sum()
    print(f"\nRazem przy --jobs {args.jobs}: oczekiwane {table['hours_expected'].sum():.1f} h, "
          f"górne oszacowanie {table['hours_upper'].sum():.1f} h (grupy uruchamiane po kolei; "
          f"górne oszacowanie liczy każde uruchomienie z rozmiarów poza próbą jako pełny limit)")
    print(by_group.to_string(float_format=lambda v: f"{v:.2f}"))
    return 0


def cmd_interactive(_args) -> int:
    from pqcbench.interactive import interactive

    interactive()
    return 0


def cmd_report(args) -> int:
    csvs = [Path(p) for p in args.runs_csv]
    if args.out:
        cross = Path(args.out)
    else:
        cross = comparison_out() if len(csvs) > 1 else csvs[0].parent
    for csv_path in csvs:
        report(csv_path, extra_figures=False)
    paths = full_report(csvs, cross)
    print(f"\nWykresy porównawcze i summary_all w: {cross} ({len(paths)} plików)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pqcbench", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("list", help="pokaż dostępne problemy i ataki").set_defaults(func=cmd_list)
    commands.add_parser("interactive", help="wybierz rodzinę i metody z menu; wykresy powstają od razu"
                        ).set_defaults(func=cmd_interactive)

    run = commands.add_parser("run", help="uruchom eksperyment")
    run.add_argument("--problem", required=True)
    run.add_argument("--attacks", nargs="+", help="domyślnie wszystkie ataki dla problemu")
    run.add_argument("--grid", nargs="+", required=True, metavar="PARAM=V1,V2",
                     help="parametry instancji, np. n=6,8,10 q=97")
    run.add_argument("--instances", type=int, default=2, help="liczba instancji na zestaw parametrów")
    run.add_argument("--repetitions", type=int, default=5, help="liczba powtórzeń na instancję")
    run.add_argument("--timeout", type=float, default=30.0, help="limit czasu jednego uruchomienia [s]")
    run.add_argument("--seed", type=int, default=1)
    run.add_argument("--out", help="katalog na wyniki, runs.csv jest dopisywany (domyślnie wyniki/<problem>)")
    run.add_argument("--jobs", type=int, default=1,
                     help="ile ataków naraz (osobne procesy; czasy mogą być zawyżone)")
    run.add_argument("--no-resume", action="store_true",
                     help="nie pomijaj uruchomień, które już są w runs.csv")
    run.set_defaults(func=cmd_run)

    rc = commands.add_parser("run-config", help="uruchom pomiar opisany plikiem JSON (experiments/)")
    rc.add_argument("config", help="np. experiments/lwe.json")
    rc.add_argument("--out", help="katalog na wyniki, wznawia pomiar, jeśli runs.csv istnieje "
                                  "(domyślnie wyniki/<problem z pliku>, np. wyniki/lwe)")
    rc.add_argument("--jobs", type=int, default=1,
                    help="ile ataków naraz; zalecane najwyżej liczba rdzeni fizycznych - 1")
    rc.add_argument("--pilot", action="store_true",
                    help="krótki przebieg próbny (siatki pilot_grid, 2 inst. x 2 powt., limit 30 s)")
    rc.add_argument("--attacks", nargs="+", help="tylko te ataki z pliku")
    rc.add_argument("--instances", type=int, help="nadpisuje plik")
    rc.add_argument("--repetitions", type=int, help="nadpisuje plik")
    rc.add_argument("--timeout", type=float, help="nadpisuje plik [s]")
    rc.add_argument("--seed", type=int, help="nadpisuje plik")
    rc.set_defaults(func=cmd_run_config)

    est = commands.add_parser("estimate", help="oszacuj czas pomiarów końcowych z przebiegu próbnego")
    est.add_argument("config", help="np. experiments/lwe.json")
    est.add_argument("pilot_csv", help="runs.csv z krótkiego przebiegu próbnego tej konfiguracji")
    est.add_argument("--jobs", type=int, default=7, help="ile ataków naraz w pomiarze końcowym")
    est.set_defaults(func=cmd_estimate)

    rep = commands.add_parser("report", help="podsumowanie i wykresy z istniejących runs.csv")
    rep.add_argument("runs_csv", nargs="+",
                     help="jeden lub więcej plików runs.csv (np. LWE i SVP, by porównać metody kratowe)")
    rep.add_argument("--out", help="katalog na wykresy i tabelę między rodzinami (domyślnie "
                                   "wyniki/porownanie dla kilku plików, katalog runs.csv dla jednego)")
    rep.set_defaults(func=cmd_report)

    args = parser.parse_args(argv)
    return args.func(args)
