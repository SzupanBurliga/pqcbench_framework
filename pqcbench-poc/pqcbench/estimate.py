"""Szacowanie czasu pomiarów końcowych na podstawie krótkiego przebiegu próbnego.

Dla każdej metody i rozmiaru z siatki konfiguracji bierzemy średni czas
jednego uruchomienia z próby (runs.csv z `run-config --instances 2 --repetitions 1
--timeout 30`), mnożymy przez liczbę uruchomień w pomiarze końcowym i dzielimy
przez `--jobs`. Uruchomienia, które w próbie przekroczyły limit, mają
nieznany czas: dolne oszacowanie liczy je jako limit próby, górne jako
limit końcowy. Uwzględniamy wczesne przerwanie (`abort_after_timeouts`,
`stop_after_zero_sizes`). Nie liczymy czasu generowania instancji (np. lambda_1
dla SVP). To rząd wielkości, nie gwarancja: czasy zależą od maszyny.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from pqcbench.config import Group


def _row_times(rows: pd.DataFrame, pilot_timeout: float, final_timeout: float):
    done = rows["status"] != "timeout"
    low = rows["wall_time_s"].where(done, pilot_timeout).fillna(pilot_timeout)
    high = rows["wall_time_s"].where(done, final_timeout).fillna(final_timeout)
    return float(low.mean()), float(high.mean())


def _interpolate(points: list[tuple[float, float, float]], size: float) -> tuple[float, float]:
    """(dolne, górne) średnie czasy przy `size`: interpolacja w skali log między rozmiarami z próby."""
    xs = [p[0] for p in points]
    result = []
    for column in (1, 2):
        ys = [np.log(max(p[column], 1e-6)) for p in points]
        if size <= xs[0] or len(xs) == 1:
            result.append(float(np.exp(ys[0])))
        elif size >= xs[-1]:
            slope = (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
            result.append(float(np.exp(ys[-1] + slope * (size - xs[-1]))))
        else:
            result.append(float(np.exp(np.interp(size, xs, ys))))
    return result[0], result[1]


def estimate_group(group: Group, pilot: pd.DataFrame, pilot_timeout: float,
                   abort_after_timeouts: int, stop_after_zero_sizes: int,
                   size_param: str = "n") -> pd.DataFrame:
    """Jeden wiersz na (atak, rozmiar): liczba uruchomień i koszt w sekundach procesora.

    Rozmiar, którego nie było w próbie, dostaje czas interpolowany (w skali log)
    z sąsiednich rozmiarów próby; za ostatnim rozmiarem próby metoda odpada,
    jeśli w próbie ostatni rozmiar miał skuteczność 0% albo same limity czasu.
    """
    runs_planned = group.instances * group.repetitions
    out = []
    for attack in group.attacks:
        measured = {}
        for size, rows in pilot[pilot["attack"] == attack].groupby("size"):
            low, high = _row_times(rows, pilot_timeout, group.timeout)
            measured[int(size)] = (low, high, bool(rows["success"].any()),
                                   bool((rows["status"] == "timeout").all()))
        points = [(s, v[0], v[1]) for s, v in sorted(measured.items())]
        last = max(measured) if measured else None
        dropped = False
        for size in group.grid[size_param]:
            if dropped or not measured:
                out.append((attack, size, 0, 0.0, 0.0))
                continue
            if size in measured:
                low, high, any_success, all_timeouts = measured[size]
            else:
                if size > last and (not measured[last][2] or measured[last][3]):
                    dropped = True
                    out.append((attack, size, 0, 0.0, 0.0))
                    continue
                low, high = _interpolate(points, size)
                any_success = size <= last
                all_timeouts = False
            if all_timeouts and abort_after_timeouts:
                n = min(abort_after_timeouts, runs_planned)
                out.append((attack, size, n, n * pilot_timeout, n * group.timeout))
                dropped = True
                continue
            out.append((attack, size, runs_planned, runs_planned * low,
                        runs_planned * min(high, group.timeout)))
            if stop_after_zero_sizes and not any_success:
                dropped = True
    return pd.DataFrame(out, columns=["attack", "size", "runs", "cpu_s_low", "cpu_s_high"])


def estimate(config_groups: list[Group], pilot: pd.DataFrame, pilot_timeout: float,
             abort_after_timeouts: int, stop_after_zero_sizes: int, jobs: int) -> pd.DataFrame:
    """Tabela: grupa, metoda, liczba uruchomień, godziny (dolne i górne oszacowanie) przy `jobs`."""
    rows = []
    for group in config_groups:
        table = estimate_group(group, pilot, pilot_timeout, abort_after_timeouts,
                               stop_after_zero_sizes)
        for attack, g in table.groupby("attack", sort=False):
            rows.append({"group": group.name, "attack": attack, "runs": int(g["runs"].sum()),
                         "hours_low": g["cpu_s_low"].sum() / 3600 / jobs,
                         "hours_high": g["cpu_s_high"].sum() / 3600 / jobs})
    return pd.DataFrame(rows)
