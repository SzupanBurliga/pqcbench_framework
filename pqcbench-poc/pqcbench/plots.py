"""Wykresy porównujące metody (z runs.csv) i zbiorcza tabela.

Dla każdej rodziny problemów (osobno):
  success      skuteczność w funkcji rozmiaru z 95% przedziałem Wilsona (pasmo)
  time         mediana czasu zegarowego uruchomień udanych (skala log), pasmo 25-75%
  memory       przyrost pamięci procesu ataku (mediana, pasmo 25-75%)
  thresholds   rozmiar, przy którym skuteczność spada poniżej 50%, i mediana czasu tam
  ops          liczba operacji, tylko między metodami o tej samej jednostce licznika

Między rodzinami:
  lattice      te same algorytmy redukcji (LLL, BKZ, BKZ 2.0) na LWE i SVP
  summary_all  tabela (CSV i Markdown): próg 50%, czas przy progu, pamięć, liczba uruchomień

Każdy wykres zapisujemy jako PNG (200 dpi) i SVG. Kolory i znaczniki zależą
od nazwy algorytmu (`pqcbench.style`), więc są takie same na wszystkich wykresach.
Na jednym panelu jest zawsze jedna oś Y.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

from pqcbench import style as st

DPI = 200
NUMERIC = ("wall_time_s", "cpu_time_s", "mem_peak_kb", "rss_peak_kb", "ops", "size")


# --- dane ----------------------------------------------------------------

def load_runs(runs_csv: str | Path) -> pd.DataFrame:
    runs = pd.read_csv(runs_csv)
    for column in NUMERIC:
        runs[column] = pd.to_numeric(runs[column], errors="coerce")
    runs["success"] = runs["success"].astype(bool)
    return runs


def lattice_dimension(problem: str, attack: str, params: str) -> float:
    """Wymiar kraty, na której pracuje algorytm: atak pierwotny na LWE n+m+1, SVP n."""
    p = json.loads(params)
    if problem == "lwe":
        return p["n"] + p["m"] + 1 if "primal" in attack else float(p["m"])
    return float(p["n"])


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """95% przedział ufności Wilsona dla odsetka sukcesów."""
    if total == 0:
        return (np.nan, np.nan)
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    half = z * np.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return (max(0.0, centre - half), min(1.0, centre + half))


def stats_table(runs: pd.DataFrame) -> pd.DataFrame:
    """Jeden wiersz na (problem, atak, rozmiar): skuteczność z CI, kwartyle czasu i pamięci."""
    rows = []
    for (problem, attack, size), g in runs.groupby(["problem", "attack", "size"]):
        ok = g[g["status"] == "ok"]
        won = g[g["success"]]
        lo, hi = wilson(int(g["success"].sum()), len(g))
        t, mem = won["wall_time_s"], ok["mem_peak_kb"] / 1024
        rows.append({
            "problem": problem, "attack": attack, "size": size, "runs": len(g),
            "successes": int(g["success"].sum()), "success_rate": g["success"].mean(),
            "ci_lo": lo, "ci_hi": hi,
            "timeouts": int((g["status"] == "timeout").sum()),
            "t_med": t.median(), "t_q25": t.quantile(0.25), "t_q75": t.quantile(0.75),
            "mem_med_mb": mem.median(), "mem_q25_mb": mem.quantile(0.25),
            "mem_q75_mb": mem.quantile(0.75), "mem_max_mb": mem.max(),
            "ops_med": ok["ops"].median(), "ops_unit": g["ops_unit"].iloc[0],
            "dim": lattice_dimension(problem, attack, g["params"].iloc[0]),
        })
    return pd.DataFrame(rows)


def threshold_50(sub: pd.DataFrame) -> tuple[float, str]:
    """Rozmiar, przy którym skuteczność pierwszy raz spada poniżej 50% (interpolacja liniowa).

    Zwraca (rozmiar, status): "crossed" (interpolacja między punktami siatki),
    "never" (skuteczność ≥ 50% na całej siatce: próg jest ≥ największy rozmiar)
    albo "below" (już na najmniejszym rozmiarze < 50%: próg jest < najmniejszy).
    """
    sub = sub.sort_values("size")
    sizes, rates = sub["size"].to_numpy(float), sub["success_rate"].to_numpy(float)
    below = np.flatnonzero(rates < 0.5)
    if below.size == 0:
        return float(sizes[-1]), "never"
    i = int(below[0])
    if i == 0:
        return float(sizes[0]), "below"
    x0, x1, y0, y1 = sizes[i - 1], sizes[i], rates[i - 1], rates[i]
    return float(x0 + (y0 - 0.5) * (x1 - x0) / (y0 - y1)), "crossed"


def time_at(sub: pd.DataFrame, size: float) -> float:
    """Mediana czasu udanych uruchomień przy `size` (interpolacja w skali log między punktami siatki)."""
    sub = sub.dropna(subset=["t_med"]).sort_values("size")
    if sub.empty:
        return np.nan
    sizes, times = sub["size"].to_numpy(float), np.log(sub["t_med"].to_numpy(float))
    if size <= sizes[0]:
        return float(np.exp(times[0]))
    if size >= sizes[-1]:
        return float(np.exp(times[-1]))
    return float(np.exp(np.interp(size, sizes, times)))


def threshold_table(stats: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (problem, attack), sub in stats.groupby(["problem", "attack"]):
        size, status = threshold_50(sub)
        rows.append({"problem": problem, "attack": attack, "threshold": size, "status": status,
                     "time_at_threshold_s": time_at(sub, size)})
    return pd.DataFrame(rows)


# --- rysowanie -----------------------------------------------------------

def save(figure, path_base: Path) -> list[Path]:
    path_base.parent.mkdir(parents=True, exist_ok=True)
    paths = []
    for extension in ("png", "svg"):
        path = path_base.with_suffix(f".{extension}")
        figure.savefig(path, dpi=DPI, facecolor=st.SURFACE)
        paths.append(path)
    plt.close(figure)
    return paths


def new_axes(rows: int = 1, height: float = 4.6, width: float = 10.5):
    figure, axes = plt.subplots(rows, 1, figsize=(width, height * rows), facecolor=st.SURFACE,
                                layout="constrained", squeeze=False)
    figure.get_layout_engine().set(h_pad=0.2)
    return figure, axes[:, 0]


def style_axis(axis, title: str, xlabel: str, ylabel: str, log: bool = False) -> None:
    axis.set_facecolor(st.SURFACE)
    axis.grid(True, which="major", color=st.GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    axis.tick_params(colors=st.TEXT_SECONDARY, length=0)
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.spines["bottom"].set_color(st.GRID)
    axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    axis.set_title(title, color=st.TEXT, fontsize=12, fontweight="bold", loc="left", pad=10)
    axis.set_xlabel(xlabel, color=st.TEXT_SECONDARY)
    axis.set_ylabel(ylabel, color=st.TEXT_SECONDARY)
    if log:
        axis.set_yscale("log")
        axis.minorticks_off()


def legend(figure, axis, handles=None, title: str | None = None, anchor=(1.01, 1.0)) -> None:
    axis.legend(handles=handles, frameon=False, labelcolor=st.TEXT, fontsize=9, title=title,
                title_fontsize=9, loc="upper left", bbox_to_anchor=anchor, borderaxespad=0)


def line_style(attack: str, label: str | None = None, **extra) -> dict:
    color, marker = st.style_for(attack)
    return dict(color=color, marker=marker, linewidth=2, markersize=7, markeredgecolor=st.SURFACE,
                markeredgewidth=1.2, label=attack if label is None else label, **extra)


def series_plot(axis, stats: pd.DataFrame, y: str, lo: str | None = None, hi: str | None = None,
                scale: float = 1.0, band_alpha: float = 0.09) -> None:
    for attack, sub in stats.groupby("attack"):
        sub = sub.dropna(subset=[y]).sort_values("size")
        if sub.empty:
            continue
        axis.plot(sub["size"], sub[y] * scale, **line_style(attack))
        if lo and hi:
            axis.fill_between(sub["size"], sub[lo] * scale, sub[hi] * scale,
                              color=st.style_for(attack)[0], alpha=band_alpha, linewidth=0)


def plot_success(stats: pd.DataFrame, problem: str, base: Path) -> list[Path]:
    figure, (axis,) = new_axes()
    series_plot(axis, stats, "success_rate", "ci_lo", "ci_hi", scale=100)
    style_axis(axis, f"{problem.upper()}: success rate (band = 95% Wilson interval)",
               st.AXIS_LABEL[problem], "success rate [%]")
    axis.set_ylim(-5, 105)
    axis.set_yticks([0, 25, 50, 75, 100])
    axis.axhline(50, color=st.TEXT_SECONDARY, linewidth=1, linestyle=":")
    legend(figure, axis)
    return save(figure, base)


def plot_time(stats: pd.DataFrame, problem: str, base: Path) -> list[Path]:
    figure, (axis,) = new_axes()
    series_plot(axis, stats, "t_med", "t_q25", "t_q75")
    style_axis(axis, f"{problem.upper()}: running time of successful runs (band = quartiles)",
               st.AXIS_LABEL[problem], "median wall-clock time [s]", log=True)
    legend(figure, axis)
    return save(figure, base)


def plot_memory(stats: pd.DataFrame, problem: str, base: Path) -> list[Path]:
    figure, (axis,) = new_axes()
    series_plot(axis, stats, "mem_med_mb", "mem_q25_mb", "mem_q75_mb")
    values = stats["mem_med_mb"].dropna()
    # skala log tylko wtedy, gdy wartości są dodatnie i rozrzucone na >= 2 rzędy wielkości
    log = len(values) > 0 and values.min() > 0 and values.max() > 100 * values.min()
    style_axis(axis, f"{problem.upper()}: peak memory of the attack (band = quartiles)",
               st.AXIS_LABEL[problem], "memory increase of the process [MB]", log=log)
    if not log:
        axis.set_ylim(bottom=0)
    legend(figure, axis)
    return save(figure, base)


def plot_thresholds(stats: pd.DataFrame, thresholds: pd.DataFrame, problem: str,
                    base: Path) -> list[Path]:
    """Dwa panele obok siebie (wspólna lista metod): próg 50% i czas przy progu."""
    table = thresholds.sort_values("threshold").reset_index(drop=True)
    height = max(3.2, 0.5 * len(table) + 1.6)
    figure, (left, right) = plt.subplots(1, 2, figsize=(11.5, height), facecolor=st.SURFACE,
                                         layout="constrained", sharey=True)
    ypos = np.arange(len(table))
    for i, row in table.iterrows():
        color, _ = st.style_for(row["attack"])
        hatch = "//" if row["status"] != "crossed" else None
        left.barh(i, row["threshold"], color=color, alpha=0.9 if hatch is None else 0.45,
                  hatch=hatch, edgecolor=color, height=0.62)
        mark = {"never": "≥ ", "below": "< "}.get(row["status"], "")
        left.text(row["threshold"], i, f"  {mark}{row['threshold']:.1f}", va="center",
                  color=st.TEXT, fontsize=9)
        t = row["time_at_threshold_s"]
        if np.isfinite(t):
            right.plot([t], [i], marker="o", markersize=9, color=color,
                       markeredgecolor=st.SURFACE, linestyle="none")
            right.text(t, i, f"   {t:.3g} s", va="center", color=st.TEXT, fontsize=9)
    left.set_yticks(ypos, table["attack"])
    left.invert_yaxis()
    style_axis(left, "Size at which success drops below 50%", st.AXIS_LABEL[problem], "")
    left.grid(axis="y", visible=False)
    left.set_xlim(0, table["threshold"].max() * 1.22)
    style_axis(right, "Median time of successful runs at that size", "wall-clock time [s]", "")
    right.set_xscale("log")
    right.grid(axis="y", visible=False)
    right.set_xlim(right.get_xlim()[0] / 1.5, right.get_xlim()[1] * 6)
    right.tick_params(labelleft=False)
    right.minorticks_off()
    figure.supxlabel("Hatched bar: threshold not reached on the grid (≥ largest size) "
                     "or already below 50% at the smallest size (<).",
                     color=st.TEXT_SECONDARY, fontsize=8.5, x=0.02, ha="left")
    return save(figure, base)


def plot_ops(stats: pd.DataFrame, problem: str, base: Path) -> list[Path]:
    """Operacje osobno dla każdej jednostki licznika; tylko jednostki z >= 2 metodami."""
    units = [u for u, g in stats.dropna(subset=["ops_med"]).groupby("ops_unit")
             if g["attack"].nunique() >= 2]
    if not units:
        return []
    figure, axes = new_axes(len(units), height=4.0)
    for axis, unit in zip(axes, units):
        sub = stats[stats["ops_unit"] == unit]
        sub = sub[sub["ops_med"] > 0]
        series_plot(axis, sub, "ops_med")
        label = st.OPS_UNIT_EN.get(unit, unit)
        style_axis(axis, f"{problem.upper()}: operation count ({label})", st.AXIS_LABEL[problem],
                   f"median count [{label}]", log=True)
        legend(figure, axis)
    return save(figure, base)


def plot_family(runs: pd.DataFrame, problem: str, out_dir: Path) -> list[Path]:
    """Pięć wykresów jednej rodziny; zwraca zapisane pliki."""
    stats = stats_table(runs[runs["problem"] == problem])
    thresholds = threshold_table(stats)
    paths: list[Path] = []
    for function, name in ((plot_success, "success"), (plot_time, "time"), (plot_memory, "memory"),
                           (plot_ops, "ops")):
        paths += function(stats, problem, out_dir / f"{problem}_{name}")
    paths += plot_thresholds(stats, thresholds, problem, out_dir / f"{problem}_thresholds")
    return paths


def plot_lattice_comparison(stats: pd.DataFrame, base: Path) -> list[Path]:
    """Algorytmy redukcji kraty na LWE (atak pierwotny) i SVP: kolor = algorytm, linia = problem."""
    keys = stats["attack"].map(st.algorithm_key)
    sub = stats[keys.notna() & stats["problem"].isin(["lwe", "svp"])].copy()
    sub["key"] = keys[sub.index]
    if sub["problem"].nunique() < 2:
        return []
    figure, axes = new_axes(2, height=4.4)
    for panel, (column, scale, ylabel, log, title) in zip(axes, (
            ("success_rate", 100, "success rate [%]", False, "success rate"),
            ("t_med", 1, "median wall-clock time of successful runs [s]", True, "running time"))):
        for (problem, key), g in sub.groupby(["problem", "key"]):
            g = g.dropna(subset=[column]).sort_values("dim")
            color, marker, _ = st.LATTICE_STYLE[key]
            panel.plot(g["dim"], g[column] * scale, color=color, marker=marker,
                       linestyle=st.PROBLEM_LINESTYLE[problem], linewidth=2, markersize=7,
                       markeredgecolor=st.SURFACE, markeredgewidth=1.2)
        style_axis(panel, f"Lattice reduction on LWE vs SVP: {title}",
                   "dimension of the lattice the algorithm works on", ylabel, log=log)
    axes[0].set_ylim(-5, 105)
    axes[0].set_yticks([0, 25, 50, 75, 100])

    present = [k for k in st.LATTICE_STYLE if k in set(sub["key"])]
    algorithms = [Line2D([], [], color=st.LATTICE_STYLE[k][0], marker=st.LATTICE_STYLE[k][1],
                         linewidth=2, markersize=7, label=st.LATTICE_STYLE[k][2]) for k in present]
    problems = [Line2D([], [], color=st.TEXT_SECONDARY, linestyle=st.PROBLEM_LINESTYLE["lwe"],
                       linewidth=2, label="LWE (primal attack: n + m + 1)"),
                Line2D([], [], color=st.TEXT_SECONDARY, linestyle=st.PROBLEM_LINESTYLE["svp"],
                       linewidth=2, label="SVP (lattice dimension n)")]
    for axis in axes:
        first = axis.legend(handles=algorithms, title="algorithm", frameon=False, fontsize=9,
                            title_fontsize=9, loc="upper left", bbox_to_anchor=(1.01, 1.0),
                            borderaxespad=0, labelcolor=st.TEXT)
        axis.add_artist(first)
        axis.legend(handles=problems, title="problem", frameon=False, fontsize=9,
                    title_fontsize=9, loc="upper left", bbox_to_anchor=(1.01, 0.42),
                    borderaxespad=0, labelcolor=st.TEXT)
    return save(figure, base)


# --- tabela zbiorcza ------------------------------------------------------

def summary_all(runs: pd.DataFrame, stats: pd.DataFrame) -> pd.DataFrame:
    thresholds = threshold_table(stats)
    rows = []
    for _, t in thresholds.iterrows():
        g = runs[(runs["problem"] == t["problem"]) & (runs["attack"] == t["attack"])]
        rows.append({
            "family": t["problem"], "method": t["attack"],
            "threshold_50": round(t["threshold"], 2), "threshold_note": t["status"],
            "median_time_at_threshold_s": t["time_at_threshold_s"],
            "max_memory_mb": g.loc[g["status"] == "ok", "mem_peak_kb"].max() / 1024,
            "runs": len(g), "timeouts": int((g["status"] == "timeout").sum()),
            "errors": int((g["status"] == "error").sum()),
        })
    return pd.DataFrame(rows).sort_values(["family", "method"]).reset_index(drop=True)


def _format_threshold(row) -> str:
    return {"never": f"≥ {row['threshold_50']:g} (not reached)",
            "below": f"< {row['threshold_50']:g}"}.get(row["threshold_note"], f"{row['threshold_50']:g}")


def summary_markdown(table: pd.DataFrame) -> str:
    lines = ["| family | method | 50% threshold (n) | median time at threshold | max memory [MB] "
             "| runs | timeouts |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for _, r in table.iterrows():
        time = "–" if pd.isna(r["median_time_at_threshold_s"]) else f"{r['median_time_at_threshold_s']:.3g} s"
        memory = "–" if pd.isna(r["max_memory_mb"]) else f"{r['max_memory_mb']:.1f}"
        lines.append(f"| {r['family']} | `{r['method']}` | {_format_threshold(r)} | {time} | "
                     f"{memory} | {r['runs']} | {r['timeouts']} |")
    return "\n".join(lines) + "\n"


def write_summary_all(runs: pd.DataFrame, out_dir: Path) -> list[Path]:
    table = summary_all(runs, stats_table(runs))
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path, md_path = out_dir / "summary_all.csv", out_dir / "summary_all.md"
    table.to_csv(csv_path, index=False)
    md_path.write_text(summary_markdown(table), encoding="utf-8")
    return [csv_path, md_path]


def full_report(runs_csvs: list[Path], cross_dir: Path) -> list[Path]:
    """Wykresy każdej rodziny (do `figures/` obok jej runs.csv) i porównania między rodzinami."""
    paths: list[Path] = []
    frames = []
    for csv_path in runs_csvs:
        runs = load_runs(csv_path)
        frames.append(runs)
        for problem in sorted(runs["problem"].unique()):
            paths += plot_family(runs, problem, csv_path.parent / "figures")
    combined = pd.concat(frames, ignore_index=True)
    stats = stats_table(combined)
    paths += plot_lattice_comparison(stats, cross_dir / "lattice_lwe_vs_svp")
    paths += write_summary_all(combined, cross_dir)
    return paths
