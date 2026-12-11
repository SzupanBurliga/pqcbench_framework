"""Szacowanie czasu pomiarów końcowych na podstawie krótkiego przebiegu próbnego.

Dla każdej metody i rozmiaru z siatki konfiguracji bierzemy średni czas
jednego uruchomienia z próby (runs.csv z `run-config --instances 2 --repetitions 1
--timeout 30`), mnożymy przez liczbę uruchomień w pomiarze końcowym i dzielimy
przez `--jobs`. Rozmiary, na których próba (limit 30 s) miała przekroczenia
czasu, i rozmiary za nią mają nieznany czas: ekstrapolujemy go wykładniczo z
ostatnich rozmiarów bez przekroczeń (wartość oczekiwana), a górne oszacowanie
liczy każde takie uruchomienie jako pełny limit końcowy. Uwzględniamy wczesne przerwanie (`abort_after_timeouts`,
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
    """(oczekiwane, górne) średnie czasy przy `size`: interpolacja w skali log między rozmiarami z próby."""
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


def _extrapolate(finished: list[tuple[float, float]], size: float) -> float | None:
    """Czas przy `size` z dopasowania wykładniczego do ostatnich <= 3 rozmiarów bez limitów czasu."""
    points = finished[-3:]
    if len(points) < 2 or points[-1][0] == points[0][0]:
        return None
    xs = np.array([p[0] for p in points], dtype=float)
    ys = np.log(np.maximum([p[1] for p in points], 1e-6))
    slope, intercept = np.polyfit(xs, ys, 1)
    if slope <= 0:
        return None
    return float(np.exp(intercept + slope * size))


def estimate_group(group: Group, pilot: pd.DataFrame, pilot_timeout: float,
                   abort_after_timeouts: int, stop_after_zero_sizes: int,
                   size_param: str = "n") -> pd.DataFrame:
    """Jeden wiersz na (atak, rozmiar): liczba uruchomień i koszt w sekundach procesora.

    - rozmiar z próby bez limitów czasu: średni czas z próby,
    - rozmiar spoza próby, ale między rozmiarami z próby: interpolacja w skali log,
    - rozmiar, w którym próba miała limity czasu, albo większy niż cała próba
      (limit próby jest krótszy od końcowego, więc metoda zajdzie dalej): czas
      z dopasowania wykładniczego do ostatnich rozmiarów bez limitów. Wartość
      oczekiwana to średni czas obcięty do limitu przy rozkładzie wykładniczym, górna
      granica: pełny limit na każde uruchomienie. Gdy przewidywany czas przekracza 1.5 limitu, liczymy tylko
      `abort_after_timeouts` uruchomień i metoda odpada,
    - metoda bez limitów czasu, która w próbie miała skuteczność 0%, odpada.
    """
    runs_planned = group.instances * group.repetitions
    timeout = group.timeout
    out = []
    for attack in group.attacks:
        measured = {}
        for size, rows in pilot[pilot["attack"] == attack].groupby("size"):
            low, high = _row_times(rows, pilot_timeout, timeout)
            measured[int(size)] = (low, high, bool(rows["success"].any()),
                                   bool((rows["status"] == "timeout").any()))
        finished = [(s, v[0]) for s, v in sorted(measured.items()) if not v[3] and v[2]]
        uncensored = [(s, v[0], v[1]) for s, v in sorted(measured.items()) if not v[3]]
        last = max(measured) if measured else None
        dropped = not measured
        for size in group.grid[size_param]:
            if dropped:
                out.append((attack, size, 0, 0.0, 0.0))
                continue
            info = measured.get(size)
            censored = info is not None and info[3]
            beyond = size > last
            if beyond and not measured[last][3] and not measured[last][2]:
                dropped = True                     # skuteczność 0% bez limitów czasu: koniec
                out.append((attack, size, 0, 0.0, 0.0))
                continue
            if info is not None and not censored:
                low, high, any_success = info[0], info[1], info[2]
            elif not beyond and not censored:
                low, high = _interpolate(uncensored, size)
                any_success = True
            else:                                  # cenzurowane limitem próby albo za próbą
                t_ext = _extrapolate(finished, size)
                if t_ext is None:                  # brak podstaw do modelu: uznajemy za beznadziejne
                    t_ext = float("inf")
                # czas do rozwiązania modelujemy rozkładem wykładniczym (tak zachowują się
                # metody Las Vegas, np. ISD): średni koszt uruchomienia to m(1 - exp(-T/m))
                low = timeout if not np.isfinite(t_ext) else t_ext * (1 - np.exp(-timeout / t_ext))
                high = timeout
                if t_ext >= 1.5 * timeout and abort_after_timeouts:
                    n = min(abort_after_timeouts, runs_planned)
                    out.append((attack, size, n, n * timeout, n * timeout))
                    dropped = True
                    continue
                any_success = True
            out.append((attack, size, runs_planned, runs_planned * low,
                        runs_planned * min(high, timeout)))
            if stop_after_zero_sizes and not any_success:
                dropped = True
    return pd.DataFrame(out, columns=["attack", "size", "runs", "cpu_s_low", "cpu_s_high"])


def estimate(config_groups: list[Group], pilot: pd.DataFrame, pilot_timeout: float,
             abort_after_timeouts: int, stop_after_zero_sizes: int, jobs: int) -> pd.DataFrame:
    """Tabela: grupa, metoda, liczba uruchomień, godziny (oczekiwane i górne oszacowanie) przy `jobs`."""
    rows = []
    for group in config_groups:
        table = estimate_group(group, pilot, pilot_timeout, abort_after_timeouts,
                               stop_after_zero_sizes)
        for attack, g in table.groupby("attack", sort=False):
            rows.append({"group": group.name, "attack": attack, "runs": int(g["runs"].sum()),
                         "hours_expected": g["cpu_s_low"].sum() / 3600 / jobs,
                         "hours_upper": g["cpu_s_high"].sum() / 3600 / jobs})
    return pd.DataFrame(rows)
