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

import pandas as pd

from pqcbench.config import Group


def _row_times(rows: pd.DataFrame, pilot_timeout: float, final_timeout: float):
    done = rows["status"] != "timeout"
    low = rows["wall_time_s"].where(done, pilot_timeout).fillna(pilot_timeout)
    high = rows["wall_time_s"].where(done, final_timeout).fillna(final_timeout)
    return float(low.mean()), float(high.mean())


def estimate_group(group: Group, pilot: pd.DataFrame, pilot_timeout: float,
                   abort_after_timeouts: int, stop_after_zero_sizes: int,
                   size_param: str = "n") -> pd.DataFrame:
    """Jeden wiersz na (atak, rozmiar): liczba uruchomień i koszt w sekundach procesora."""
    runs_planned = group.instances * group.repetitions
    out = []
    for attack in group.attacks:
        dropped = False
        for size in group.grid[size_param]:
            rows = pilot[(pilot["attack"] == attack) & (pilot["size"] == size)]
            if dropped:
                out.append((attack, size, 0, 0.0, 0.0))
                continue
            if rows.empty:
                # próba tu nie dotarła (atak odpadł wcześniej): w pomiarze też odpadnie
                out.append((attack, size, 0, 0.0, 0.0))
                dropped = True
                continue
            low, high = _row_times(rows, pilot_timeout, group.timeout)
            all_timeouts = bool((rows["status"] == "timeout").all())
            if all_timeouts and abort_after_timeouts:
                n = min(abort_after_timeouts, runs_planned)
                out.append((attack, size, n, n * pilot_timeout, n * group.timeout))
                dropped = True
                continue
            out.append((attack, size, runs_planned, runs_planned * low, runs_planned * high))
            if stop_after_zero_sizes and not rows["success"].any():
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
