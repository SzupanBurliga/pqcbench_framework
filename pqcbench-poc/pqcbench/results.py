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


def _style_axes(axes) -> None:
    for axis in axes:
        axis.set_facecolor(SURFACE)
        axis.grid(True, which="major", color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(colors=TEXT_SECONDARY, length=0)
        for side in ("top", "right", "left"):
            axis.spines[side].set_visible(False)
        axis.spines["bottom"].set_color(GRID)


def _has_quality(summary: pd.DataFrame) -> bool:
    return "quality_mean" in summary.columns and summary["quality_mean"].notna().any()


def plot(summary: pd.DataFrame, path: str | Path) -> None:
    """Mediana czasu (skala log) i skuteczność w funkcji rozmiaru.

    Jeśli problem zgłasza jakość rozwiązania (np. SVP: ||v|| / lambda_1),
    dochodzi trzeci panel z jej średnią (mediana ukrywa porażki, dopóki
    skuteczność jest powyżej 50%).
    """
    problem = summary["problem"].iloc[0]
    quality = _has_quality(summary)
    ratios = [3, 2, 2] if quality else [3, 2]

    figure, axes = plt.subplots(
        len(ratios), 1, figsize=(8, 9.5 if quality else 7), sharex=True, facecolor=SURFACE,
        gridspec_kw={"height_ratios": ratios},
    )
    ax_time, ax_success = axes[0], axes[1]

    for _, style, data in _series(summary):
        timed = data.dropna(subset=["time_median_s"])
        ax_time.plot(timed["size"], timed["time_median_s"], **style)
        ax_success.plot(data["size"], data["success_rate"] * 100, **style)
        if quality:
            rated = data.dropna(subset=["quality_mean"])
            axes[2].plot(rated["size"], rated["quality_mean"], **style)

    ax_time.set_yscale("log")
    ax_time.minorticks_off()
    ax_time.set_ylabel("mediana czasu [s]", color=TEXT_SECONDARY)
    ax_time.set_title(f"Problem {problem.upper()}: czas działania i skuteczność metod",
                      color=TEXT, fontsize=13, fontweight="bold", loc="left", pad=12)
    ax_time.legend(frameon=False, labelcolor=TEXT, loc="best", fontsize=9)

    ax_success.set_ylabel("skuteczność [%]", color=TEXT_SECONDARY)
    ax_success.set_ylim(-5, 105)
    ax_success.set_yticks([0, 25, 50, 75, 100])

    if quality:
        axes[2].set_ylabel("średnia ||v|| / λ₁", color=TEXT_SECONDARY)
        axes[2].axhline(1.0, color=TEXT_SECONDARY, linewidth=1, linestyle="--")

    axes[-1].set_xlabel("rozmiar instancji (n)", color=TEXT_SECONDARY)
    _style_axes(axes)
    figure.tight_layout()
    figure.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(figure)


def plot_resources(summary: pd.DataFrame, path: str | Path) -> None:
    """Zużycie zasobów: czas procesora, szczytowa pamięć ataku i liczba operacji.

    Liczba operacji ma inną jednostkę dla każdej metody (legenda podaje jaką),
    więc porównujemy na tym panelu tempo wzrostu, nie wartości między metodami.
    """
    problem = summary["problem"].iloc[0]
    figure, (ax_cpu, ax_mem, ax_ops) = plt.subplots(
        3, 1, figsize=(8, 10), sharex=True, facecolor=SURFACE,
    )

    for attack, style, data in _series(summary):
        cpu = data.dropna(subset=["cpu_median_s"])
        ax_cpu.plot(cpu["size"], cpu["cpu_median_s"], **style)
        mem = data.dropna(subset=["mem_peak_mean_kb"])
        ax_mem.plot(mem["size"], mem["mem_peak_mean_kb"] / 1024, **style)
        ops = data[data["ops_mean"] > 0]
        unit = data["ops_unit"].iloc[0]
        ax_ops.plot(ops["size"], ops["ops_mean"], **{**style, "label": f"{attack} ({unit})"})

    ax_cpu.set_yscale("log")
    ax_cpu.minorticks_off()
    ax_cpu.set_ylabel("mediana czasu CPU [s]", color=TEXT_SECONDARY)
    ax_cpu.set_title(f"Problem {problem.upper()}: zużycie zasobów",
                     color=TEXT, fontsize=13, fontweight="bold", loc="left", pad=12)
    ax_cpu.legend(frameon=False, labelcolor=TEXT, loc="best", fontsize=9)

    ax_mem.set_ylabel("przyrost pamięci ataku [MB]", color=TEXT_SECONDARY)
    ax_mem.set_ylim(bottom=0)

    ax_ops.set_yscale("log")
    ax_ops.minorticks_off()
    ax_ops.set_ylabel("średnia liczba operacji", color=TEXT_SECONDARY)
    ax_ops.legend(frameon=False, labelcolor=TEXT, loc="best", fontsize=8)
    ax_ops.set_xlabel("rozmiar instancji (n)", color=TEXT_SECONDARY)

    _style_axes((ax_cpu, ax_mem, ax_ops))
    figure.tight_layout()
    figure.savefig(path, dpi=150, facecolor=SURFACE)
    plt.close(figure)
