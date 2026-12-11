"""Runner: uruchamia ataki na instancjach i zbiera wyniki.

Plan eksperymentu:
  dla każdego zestawu parametrów (np. kolejne n)
    dla każdej instancji (osobne ziarno)
      dla każdego powtórzenia: losowa zmiana kolejności danych
        dla każdego ataku: uruchomienie w osobnym procesie z limitem czasu
"""

from __future__ import annotations

import itertools
import json
import multiprocessing
import os
import threading
import zlib
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from typing import Callable, Iterable

import numpy as np

from pqcbench.core import Instance, get_attack, get_problem
from pqcbench.metrics import worker

_SPAWN = multiprocessing.get_context("spawn")

#: biblioteki numeryczne w procesie ataku mają działać jednowątkowo: inaczej
#: czas zależałby od liczby rdzeni, a równoległe uruchomienia (--jobs) biłyby
#: się o procesor. Zmienne dziedziczą procesy potomne (spawn).
SINGLE_THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                     "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")


def _single_thread_children() -> None:
    for name in SINGLE_THREAD_ENV:
        os.environ[name] = "1"

EMPTY_METRICS = {
    "wall_time_s": None,
    "cpu_time_s": None,
    "ops": None,
    "rss_peak_kb": None,
    "mem_peak_kb": None,
    "error": "",
}


def run_single(attack_name: str, instance: Instance, timeout: float) -> dict:
    """Uruchamia jeden atak na jednej instancji i zwraca metryki.

    Atak dostaje instancję bez rozwiązania. Wynik sprawdza proces nadrzędny.
    Pole status: "ok" (atak się zakończył), "timeout" albo "error".
    """
    problem = get_problem(instance.problem)
    attack = get_attack(attack_name)
    if attack.problem != instance.problem:
        raise ValueError(f"Atak '{attack_name}' nie dotyczy problemu '{instance.problem}'")

    _single_thread_children()
    receiver, sender = _SPAWN.Pipe(duplex=False)
    process = _SPAWN.Process(target=worker, args=(attack_name, instance.public(), sender))
    process.start()
    sender.close()

    result = dict(EMPTY_METRICS)
    try:
        if receiver.poll(timeout):
            result.update(receiver.recv())
        else:
            result["status"] = "timeout"
    except EOFError:
        result.update(status="error", error="proces ataku zakończył się bez wyniku")
    finally:
        if process.is_alive():
            process.terminate()
        process.join()
        receiver.close()

    solution = result.pop("solution", None)
    finished = result["status"] == "ok"
    result["success"] = bool(finished and problem.verify(instance, solution))
    result["quality"] = problem.quality(instance, solution) if finished else None
    return result


def expand_grid(grid: dict[str, list]) -> list[dict]:
    """{"n": [8, 10], "q": [97]} -> [{"n": 8, "q": 97}, {"n": 10, "q": 97}]"""
    keys = list(grid)
    return [dict(zip(keys, values)) for values in itertools.product(*(grid[k] for k in keys))]


#: kolumny identyfikujące jedno uruchomienie (do wznawiania przerwanych pomiarów)
RUN_KEY = ("attack", "size", "instance", "repetition", "instance_seed")


def run_key(row: dict) -> tuple:
    return tuple(int(row[k]) if k != "attack" else str(row[k]) for k in RUN_KEY)


def load_done(runs_csv) -> list[dict]:
    """Wiersze już zapisane w runs.csv (puste, gdy pliku nie ma)."""
    import pandas as pd
    from pathlib import Path

    path = Path(runs_csv)
    if not path.exists() or path.stat().st_size == 0:
        return []
    return pd.read_csv(path, usecols=lambda c: c in (*RUN_KEY, "status", "success")).to_dict("records")


def _generate(problem_name: str, params: dict, seed: int) -> Instance:
    return get_problem(problem_name).generate(params, seed)


def instance_seed_for(seed: int, spawn_key: tuple[int, int]) -> int:
    sequence = np.random.SeedSequence(entropy=seed, spawn_key=spawn_key)
    return int(sequence.generate_state(1)[0])


def run_experiment(
    problem_name: str,
    attack_names: Iterable[str],
    grid: dict[str, list],
    instances: int = 2,
    repetitions: int = 5,
    timeout: float = 30.0,
    seed: int = 1,
    on_row: Callable[[dict], None] | None = None,
    jobs: int = 1,
    existing: list[dict] | None = None,
    seed_mode: str = "index",
    abort_after_timeouts: int = 0,
    stop_after_zero_sizes: int = 0,
    log: Callable[[str], None] | None = None,
) -> list[dict]:
    """Uruchamia pełny eksperyment i zwraca listę nowych wierszy (jeden na uruchomienie).

    `on_row` jest wywoływane po każdym uruchomieniu (zawsze pod blokadą, także
    przy jobs > 1), co pozwala zapisywać wyniki na bieżąco i nie tracić ich
    przy przerwaniu eksperymentu.

    existing  wiersze już zapisane (z `load_done`): uruchomienia o tym samym
              (atak, rozmiar, instancja, powtórzenie, ziarno) są pomijane,
              więc przerwany pomiar wystarczy uruchomić ponownie
    jobs      ile ataków działa naraz (osobne procesy); czasy mogą być wtedy
              zawyżone, bo procesy dzielą procesor i pamięć podręczną
    seed_mode "index": ziarno instancji zależy od numeru zestawu parametrów w
              siatce (tak było od początku); "params": od samych parametrów,
              więc ten sam rozmiar ma te same instancje w każdej siatce
    abort_after_timeouts  jeśli tyle pierwszych uruchomień ataku na danym
              rozmiarze skończyło się limitem czasu, reszta tego rozmiaru
              jest pomijana (0 = nigdy)
    stop_after_zero_sizes po tylu kolejnych rozmiarach ze skutecznością 0%
              atak nie jest uruchamiany na większych rozmiarach (0 = nigdy)
    """
    problem = get_problem(problem_name)
    attack_names = list(attack_names)
    existing = existing or []
    done = {run_key(r) for r in existing}
    rows: list[dict] = []
    lock = threading.Lock()
    say = log or (lambda _msg: None)

    # statystyki wcześniejszych wierszy: (atak, rozmiar) -> [uruchomienia, sukcesy, timeouty]
    stats: dict[tuple, list[int]] = {}
    for r in existing:
        entry = stats.setdefault((r["attack"], int(r["size"])), [0, 0, 0])
        entry[0] += 1
        entry[1] += bool(r.get("success"))
        entry[2] += r.get("status") == "timeout"

    zero_streak = {name: 0 for name in attack_names}
    dropped: set[str] = set()
    pool = ThreadPoolExecutor(max_workers=max(1, jobs))
    generator = ProcessPoolExecutor(max_workers=max(1, jobs), mp_context=_SPAWN) if jobs > 1 else None

    try:
        for param_index, params in enumerate(expand_grid(grid)):
            key = (param_index if seed_mode == "index"
                   else zlib.crc32(json.dumps(params, sort_keys=True).encode()))
            seeds = [instance_seed_for(seed, (key, i)) for i in range(instances)]
            active = [a for a in attack_names if a not in dropped]

            # kolejność: bez abortu jak dotąd (instancja, powtórzenie); z abortem
            # najpierw różne instancje, żeby pierwsze próby były reprezentatywne
            pairs = [(i, r) for i in range(instances) for r in range(repetitions)]
            if abort_after_timeouts:
                pairs = [(i, r) for r in range(repetitions) for i in range(instances)]

            size = params.get(problem.size_param)
            if size is None:  # rozmiar wynika z innych parametrów: znamy go dopiero z instancji
                size = problem.generate(params, seeds[0]).params[problem.size_param]
            size = int(size)
            todo = [(name, i, r) for i, r in pairs for name in active
                    if (name, size, i, r, seeds[i]) not in done]
            # instancje generujemy tylko tam, gdzie coś zostało do zrobienia
            needed = sorted({i for _, i, _ in todo})
            futures = {i: generator.submit(_generate, problem_name, params, seeds[i])
                       for i in needed} if generator else {}
            bases = {i: (futures[i].result() if generator else problem.generate(params, seeds[i]))
                     for i in needed}

            counters = {a: list(stats.get((a, size), [0, 0, 0])) for a in active}
            aborted: set[str] = set()

            def abort_check(name: str) -> None:
                runs_, _succ, timeouts_ = counters[name]
                if abort_after_timeouts and runs_ >= abort_after_timeouts and timeouts_ == runs_:
                    aborted.add(name)

            for name in active:
                abort_check(name)

            def task(item) -> dict | None:
                attack_name, instance_index, repetition = item
                if attack_name in aborted:
                    return None
                base = bases[instance_index]
                instance_seed = seeds[instance_index]
                shuffle_rng = np.random.default_rng([instance_seed, repetition])
                instance = problem.shuffle(base, shuffle_rng)
                metrics = run_single(attack_name, instance, timeout)
                row = {
                    "problem": problem_name,
                    "attack": attack_name,
                    "size": size,
                    "params": json.dumps(base.params, sort_keys=True),
                    "instance": instance_index,
                    "instance_seed": instance_seed,
                    "repetition": repetition,
                    "ops_unit": get_attack(attack_name).ops_unit,
                    "timeout_s": timeout,
                    **metrics,
                }
                with lock:
                    rows.append(row)
                    entry = counters[attack_name]
                    entry[0] += 1
                    entry[1] += bool(row["success"])
                    entry[2] += row["status"] == "timeout"
                    abort_check(attack_name)
                    if on_row:
                        on_row(row)
                return row

            list(pool.map(task, todo))

            for name in active:
                stats[(name, size)] = counters[name]
                if name in aborted:
                    say(f"{name}: n={size} pominięto resztę uruchomień "
                        f"(pierwsze {abort_after_timeouts} to limit czasu)")
                runs_, succ, _ = counters[name]
                if stop_after_zero_sizes and runs_ and succ == 0:
                    zero_streak[name] += 1
                    if zero_streak[name] >= stop_after_zero_sizes:
                        dropped.add(name)
                        say(f"{name}: skuteczność 0% przy n={size}, pomijam większe rozmiary")
                elif runs_:
                    zero_streak[name] = 0
    finally:
        pool.shutdown(wait=True)
        if generator:
            generator.shutdown(wait=True)
    return rows
