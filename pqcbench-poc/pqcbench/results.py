"""Zapis wyników do CSV, podsumowanie statystyczne i wykres porównawczy."""

from __future__ import annotations

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

FIELDS = [
    "problem",
    "attack",
    "size",
    "params",
    "instance",
    "instance_seed",
    "repetition",
    "status",
    "success",
    "wall_time_s",
    "cpu_time_s",
    "mem_peak_kb",
    "rss_peak_kb",
    "ops",
    "ops_unit",
    "timeout_s",
    "error",
    "quality",
]


class RunWriter:
    """Dopisuje wiersze do pliku CSV; nagłówek tylko w nowym pliku."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._new = not self.path.exists() or self.path.stat().st_size == 0
        self.fields = FIELDS
        if not self._new:
            # dopisujemy do starszego pliku: trzymamy się jego nagłówka
            with self.path.open(newline="", encoding="utf-8") as handle:
                self.fields = next(csv.reader(handle))

    def write(self, row: dict) -> None:
        with self.path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=self.fields, extrasaction="ignore")
            if self._new:
                writer.writeheader()
                self._new = False
            writer.writerow(row)


def summarize(runs_csv: str | Path) -> pd.DataFrame:
    """Jeden wiersz na (problem, atak, rozmiar).

    Skuteczność liczymy po wszystkich uruchomieniach (limit czasu = porażka).
    Czas, pamięć, liczbę operacji i jakość liczymy po uruchomieniach, które się zakończyły.
    Pliki bez kolumny quality (starsze wyniki) dostają w podsumowaniu puste wartości.
    """
    runs = pd.read_csv(runs_csv)
    if "quality" not in runs.columns:
        runs["quality"] = float("nan")
    # puste pole w kolumnie z dużymi liczbami potrafi zamienić ją w tekst
    for column in ("wall_time_s", "cpu_time_s", "mem_peak_kb", "rss_peak_kb", "ops", "quality"):
        runs[column] = pd.to_numeric(runs[column], errors="coerce")
    done = runs[runs["status"] == "ok"]
    keys = ["problem", "attack", "size"]

    summary = runs.groupby(keys).agg(
        runs=("status", "size"),
        success_rate=("success", "mean"),
        timeouts=("status", lambda s: int((s == "timeout").sum())),
        errors=("status", lambda s: int((s == "error").sum())),
        ops_unit=("ops_unit", "first"),
    )
    stats = done.groupby(keys).agg(
        time_median_s=("wall_time_s", "median"),
        time_mean_s=("wall_time_s", "mean"),
        time_std_s=("wall_time_s", "std"),
        cpu_median_s=("cpu_time_s", "median"),
        cpu_mean_s=("cpu_time_s", "mean"),
        mem_peak_mean_kb=("mem_peak_kb", "mean"),
        rss_peak_mean_kb=("rss_peak_kb", "mean"),
        ops_mean=("ops", "mean"),
        quality_median=("quality", "median"),
        quality_mean=("quality", "mean"),
        quality_max=("quality", "max"),
    )
    columns = [
        "runs",
        "success_rate",
        "timeouts",
        "errors",
        "time_median_s",
        "time_mean_s",
        "time_std_s",
        "cpu_median_s",
        "cpu_mean_s",
        "mem_peak_mean_kb",
        "rss_peak_mean_kb",
        "ops_mean",
        "ops_unit",
        "quality_median",
        "quality_mean",
        "quality_max",
    ]
    return summary.join(stats, how="left")[columns].reset_index()


# Kolory i znaczniki przypisane na stałe do kolejnych serii (paleta sprawdzona
# pod kątem daltonizmu; serie odróżnia też kształt znacznika).
SERIES_STYLE = [
    ("#2a78d6", "o"),
    ("#eb6834", "s"),
    ("#1baf7a", "^"),
    ("#eda100", "D"),
    ("#e87ba4", "v"),
    ("#008300", "P"),
    ("#4a3aa7", "X"),
    ("#e34948", "*"),
]
SURFACE = "#fcfcfb"
TEXT = "#0b0b0b"
TEXT_SECONDARY = "#52514e"
GRID = "#e4e3df"


def _series(summary: pd.DataFrame):
    """(atak, styl linii, dane posortowane po rozmiarze) w stałej kolejności."""
    for index, attack in enumerate(sorted(summary["attack"].unique())):
        color, marker = SERIES_STYLE[index % len(SERIES_STYLE)]
        style = dict(color=color, marker=marker, linewidth=2, markersize=8,
                     markeredgecolor=SURFACE, markeredgewidth=1.5, label=attack)
        yield attack, style, summary[summary["attack"] == attack].sort_values("size")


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
}

X_LABEL = "instance size (n)"


def _style_axes(axes) -> None:
    for axis in axes:
        axis.set_facecolor(SURFACE)
        axis.grid(True, which="major", color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(colors=TEXT_SECONDARY, length=0, labelbottom=True)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
        axis.spines["bottom"].set_color(GRID)
        axis.set_xlabel(X_LABEL, color=TEXT_SECONDARY)


def _panel(axis, title: str, ylabel: str, log: bool = False) -> None:
    """Tytuł, opis osi Y i legenda (po prawej, poza obszarem danych) jednego panelu."""
    axis.set_title(title, color=TEXT, fontsize=12, fontweight="bold", loc="left", pad=10)
    axis.set_ylabel(ylabel, color=TEXT_SECONDARY)
    if log:
        axis.set_yscale("log")
        axis.minorticks_off()
    axis.legend(frameon=False, labelcolor=TEXT, fontsize=9,
                loc="upper left", bbox_to_anchor=(1.01, 1.0), borderaxespad=0)


def _figure(panels: int):
    """Panele jeden pod drugim, każdy z własną osią X (bez sharex)."""
    figure, axes = plt.subplots(panels, 1, figsize=(11, 4.2 * panels), facecolor=SURFACE,
                                layout="constrained")
    figure.get_layout_engine().set(h_pad=0.25)
    return figure, axes


def _has_quality(summary: pd.DataFrame) -> bool:
    return "quality_mean" in summary.columns and summary["quality_mean"].notna().any()


def plot(summary: pd.DataFrame, path: str | Path) -> None:
    """Mediana czasu (skala log) i skuteczność w funkcji rozmiaru.

    Jeśli problem zgłasza jakość rozwiązania (np. SVP: ||v|| / lambda_1),
    dochodzi trzeci panel z jej średnią (mediana ukrywa porażki, dopóki
    skuteczność jest powyżej 50%). Każdy panel ma własną oś X i legendę,
    więc da się go wyciąć osobno (np. na slajd).
    """
    problem = summary["problem"].iloc[0].upper()
    quality = _has_quality(summary)
    figure, axes = _figure(3 if quality else 2)
    ax_time, ax_success = axes[0], axes[1]

    for _, style, data in _series(summary):
        timed = data.dropna(subset=["time_median_s"])
        ax_time.plot(timed["size"], timed["time_median_s"], **style)
        ax_success.plot(data["size"], data["success_rate"] * 100, **style)
        if quality:
            rated = data.dropna(subset=["quality_mean"])
            axes[2].plot(rated["size"], rated["quality_mean"], **style)

    _panel(ax_time, f"{problem}: running time", "median wall-clock time [s]", log=True)
    _panel(ax_success, f"{problem}: success rate", "success rate [%]")
    ax_success.set_ylim(-5, 105)
    ax_success.set_yticks([0, 25, 50, 75, 100])

    if quality:
        _panel(axes[2], f"{problem}: solution quality (1.0 = exact)", "mean ||v|| / λ₁")
        axes[2].axhline(1.0, color=TEXT_SECONDARY, linewidth=1, linestyle="--")

    _style_axes(axes)
    figure.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(figure)


def plot_resources(summary: pd.DataFrame, path: str | Path) -> None:
    """Zużycie zasobów: czas procesora, szczytowa pamięć ataku i liczba operacji.

    Liczba operacji ma inną jednostkę dla każdej metody (legenda podaje jaką),
    więc porównujemy na tym panelu tempo wzrostu, nie wartości między metodami.
    """
    problem = summary["problem"].iloc[0].upper()
    figure, (ax_cpu, ax_mem, ax_ops) = _figure(3)

    for attack, style, data in _series(summary):
        cpu = data.dropna(subset=["cpu_median_s"])
        ax_cpu.plot(cpu["size"], cpu["cpu_median_s"], **style)
        mem = data.dropna(subset=["mem_peak_mean_kb"])
        ax_mem.plot(mem["size"], mem["mem_peak_mean_kb"] / 1024, **style)
        ops = data[data["ops_mean"] > 0]
        unit = data["ops_unit"].iloc[0]
        unit = OPS_UNIT_EN.get(unit, unit)
        ax_ops.plot(ops["size"], ops["ops_mean"], **{**style, "label": f"{attack} ({unit})"})

    _panel(ax_cpu, f"{problem}: CPU time", "median CPU time [s]", log=True)
    _panel(ax_mem, f"{problem}: peak memory of the attack", "memory increase [MB]")
    ax_mem.set_ylim(bottom=0)
    _panel(ax_ops, f"{problem}: operation count (units differ per method)",
           "mean operation count", log=True)

    _style_axes((ax_cpu, ax_mem, ax_ops))
    figure.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(figure)
