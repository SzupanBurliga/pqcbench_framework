import json

import numpy as np
import pandas as pd
import pytest

from pqcbench import cli, plots, style
from pqcbench.results import FIELDS


def synthetic_runs(problem, attacks, sizes, params, rng_seed=0):
    """Sztuczne runs.csv: skuteczność spada z rozmiarem, czas rośnie wykładniczo."""
    rng = np.random.default_rng(rng_seed)
    rows = []
    for a_index, attack in enumerate(attacks):
        for size in sizes:
            p_success = float(np.clip(1.2 - (size - sizes[0]) / (sizes[-1] - sizes[0] + 1) - 0.1 * a_index, 0, 1))
            for instance in range(3):
                for repetition in range(3):
                    ok = rng.random() < p_success
                    rows.append({
                        "problem": problem, "attack": attack, "size": size,
                        "params": json.dumps(params(size), sort_keys=True), "instance": instance,
                        "instance_seed": instance, "repetition": repetition,
                        "status": "ok" if ok or rng.random() < 0.5 else "timeout", "success": ok,
                        "wall_time_s": 0.001 * 1.3 ** size * (1 + a_index), "cpu_time_s": 0.1,
                        "mem_peak_kb": 1000 + 10 * size, "rss_peak_kb": 5000,
                        "ops": 100 * 1.2 ** size, "ops_unit": "węzły enumeracji w BKZ" if "bkz" in attack else "inne",
                        "timeout_s": 60, "error": "", "quality": np.nan,
                    })
    frame = pd.DataFrame(rows)
    frame.loc[frame["status"] == "timeout", ["wall_time_s", "ops", "mem_peak_kb"]] = np.nan
    return frame[FIELDS]


def test_same_algorithm_has_same_style_in_lwe_and_svp():
    for key in style.LATTICE_STYLE:
        assert style.style_for(f"lwe-primal-{key}") == style.style_for(f"svp-{key}")
    # kolory metod w obrębie jednej rodziny są różne
    for names in (["sd-prange", "sd-lee-brickell-p1", "sd-lee-brickell-p2", "sd-stern-p1",
                   "sd-stern-p2", "sd-dumer-p1", "sd-dumer-p2", "sd-bruteforce"],
                  ["mq-bruteforce", "mq-groebner", "mq-groebner-slimgb", "mq-groebner-brial",
                   "mq-groebner-hybrid-g2", "mq-sat-cms", "mq-sat-cnf", "mq-fes", "mq-xl"]):
        assert len({style.style_for(n) for n in names}) == len(names)


def test_wilson_interval():
    lo, hi = plots.wilson(5, 10)
    assert lo < 0.5 < hi and 0.23 < lo < 0.25 and 0.75 < hi < 0.77
    assert plots.wilson(0, 10)[0] == 0.0 and plots.wilson(10, 10)[1] == 1.0
    assert np.isnan(plots.wilson(0, 0)[0])


def test_threshold_interpolation_and_censoring():
    def sub(rates):
        return pd.DataFrame({"size": [10, 20, 30, 40][:len(rates)], "success_rate": rates})
    assert plots.threshold_50(sub([1.0, 0.75, 0.25, 0.0])) == (25.0, "crossed")
    assert plots.threshold_50(sub([1.0, 1.0, 0.75])) == (30.0, "never")
    assert plots.threshold_50(sub([0.25, 0.0])) == (10.0, "below")


def test_time_at_threshold_interpolates_in_log_scale():
    sub = pd.DataFrame({"size": [10, 20], "t_med": [1.0, 100.0]})
    assert plots.time_at(sub, 15) == pytest.approx(10.0)


def test_full_report_writes_all_figures_and_summary(tmp_path):
    lwe = synthetic_runs("lwe", ["lwe-primal-lll", "lwe-primal-bkz20", "lwe-bdd-lll", "lwe-bruteforce"],
                         [10, 20, 30, 40], lambda n: {"n": n, "m": 2 * n, "q": 97, "eta": 2})
    svp = synthetic_runs("svp", ["svp-lll", "svp-bkz20", "svp-gauss-sieve"], [10, 20, 30],
                         lambda n: {"n": n, "k": n // 2, "q": 1021})
    for name, frame in (("lwe", lwe), ("svp", svp)):
        (tmp_path / name).mkdir()
        frame.to_csv(tmp_path / name / "runs.csv", index=False)
    out = tmp_path / "cmp"
    paths = plots.full_report([tmp_path / "lwe" / "runs.csv", tmp_path / "svp" / "runs.csv"], out)
    names = {p.name for p in paths}
    for family in ("lwe", "svp"):
        for kind in ("success", "time", "memory", "thresholds"):
            assert f"{family}_{kind}.png" in names and f"{family}_{kind}.svg" in names
    assert "lwe_ops.png" in names                       # dwie metody BKZ-owe z tą samą jednostką
    assert "lattice_lwe_vs_svp.png" in names and "lattice_lwe_vs_svp.svg" in names
    table = pd.read_csv(out / "summary_all.csv")
    assert set(table["family"]) == {"lwe", "svp"} and len(table) == 7
    assert {"threshold_50", "median_time_at_threshold_s", "max_memory_mb", "runs", "timeouts"} <= set(table.columns)
    assert "| lwe | `lwe-primal-lll` |" in (out / "summary_all.md").read_text()


def test_ops_figure_only_compares_methods_with_same_unit(tmp_path):
    frame = synthetic_runs("svp", ["svp-lll", "svp-gauss-sieve"], [10, 20, 30],
                           lambda n: {"n": n, "k": n // 2, "q": 1021})
    frame["ops_unit"] = np.where(frame["attack"] == "svp-lll", "zamiany wektorów w LLL",
                                 "redukcje par wektorów")
    stats = plots.stats_table(frame)
    assert plots.plot_ops(stats, "svp", tmp_path / "ops") == []   # żadna jednostka nie ma 2 metod


def test_lattice_dimension_definitions():
    assert plots.lattice_dimension("lwe", "lwe-primal-lll", '{"n": 20, "m": 40}') == 61
    assert plots.lattice_dimension("lwe", "lwe-bdd-lll", '{"n": 20, "m": 40}') == 40
    assert plots.lattice_dimension("svp", "svp-lll", '{"n": 30, "k": 15, "q": 1021}') == 30


def test_report_command_on_old_results(tmp_path):
    """Stare wyniki (bez nowych kolumn i metod) nadal przechodzą przez `report`."""
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    source = root / "wyniki_svp" / "runs.csv"
    if not source.exists():
        pytest.skip("brak katalogu wyniki_svp")
    runs = pd.read_csv(source)
    runs = runs[runs["size"].isin([10, 14, 18])]
    (tmp_path / "svp").mkdir()
    runs.to_csv(tmp_path / "svp" / "runs.csv", index=False)
    assert cli.main(["report", str(tmp_path / "svp" / "runs.csv")]) == 0
    assert (tmp_path / "svp" / "figures" / "svp_success.png").exists()
