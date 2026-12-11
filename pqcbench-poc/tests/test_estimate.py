import pandas as pd

from pqcbench.config import Group
from pqcbench.estimate import estimate, estimate_group


def pilot_rows(attack, data):
    """data: {rozmiar: [(status, success, czas)]}"""
    rows = [{"attack": attack, "size": size, "status": status, "success": success,
             "wall_time_s": None if status == "timeout" else t}
            for size, runs in data.items() for status, success, t in runs]
    return pd.DataFrame(rows)


def group(sizes, timeout=300):
    return Group("g", ["a"], {"n": sizes}, instances=10, repetitions=10, timeout=timeout)


def test_cost_is_runs_times_mean_time_and_stops_after_zero_success():
    pilot = pilot_rows("a", {10: [("ok", True, 1.0)] * 2, 20: [("ok", True, 3.0)] * 2,
                             30: [("ok", False, 5.0)] * 2})
    table = estimate_group(group([10, 20, 30, 40]), pilot, 30, 10, 1)
    assert table["runs"].tolist() == [100, 100, 100, 0]            # po 0% odpada
    assert table["cpu_s_low"].tolist() == [100.0, 300.0, 500.0, 0.0]


def test_all_timeouts_cost_only_abort_after_timeouts_and_drop_the_rest():
    pilot = pilot_rows("a", {10: [("ok", True, 1.0)] * 2, 20: [("timeout", False, 0)] * 2})
    table = estimate_group(group([10, 20, 30]), pilot, 30, 10, 1)
    assert table["runs"].tolist() == [100, 10, 0]
    assert table.loc[1, "cpu_s_low"] == table.loc[1, "cpu_s_high"] == 10 * 300


def test_size_missing_from_pilot_is_interpolated_in_log_scale():
    pilot = pilot_rows("a", {10: [("ok", True, 1.0)] * 2, 30: [("ok", True, 100.0)] * 2})
    table = estimate_group(group([10, 20, 30]), pilot, 30, 10, 1)
    assert abs(table.loc[1, "cpu_s_low"] - 100 * 10.0) < 1e-6      # geometryczna środkowa


def test_total_hours_divide_by_jobs():
    pilot = pilot_rows("a", {10: [("ok", True, 36.0)] * 2})
    result = estimate([group([10])], pilot, 30, 10, 1, jobs=4)
    assert abs(result["hours_expected"].iloc[0] - 100 * 36 / 3600 / 4) < 1e-9


def test_sizes_beyond_a_censored_pilot_are_extrapolated_exponentially():
    """Próba (limit 30 s) kończy się na n = 30, ale limit końcowy 300 s pozwala zajść dalej."""
    pilot = pilot_rows("a", {10: [("ok", True, 1.0)] * 2, 20: [("ok", True, 3.0)] * 2,
                             30: [("ok", True, 9.0)] * 2, 40: [("timeout", False, 0)] * 2})
    table = estimate_group(group([10, 20, 30, 40, 50, 60, 70]), pilot, 30, 10, 1)
    # czas rośnie 3x co 10: n=40 -> 27 s, n=50 -> 81 s, n=60 -> 243 s, n=70 -> 729 s >= 1.5 * 300
    assert table["runs"].tolist() == [100, 100, 100, 100, 100, 100, 10]
    assert abs(table.loc[3, "cpu_s_low"] - 100 * 27 * (1 - 2.718281828 ** (-300 / 27))) < 1e-3
    assert 100 * 243 * 0.5 < table.loc[5, "cpu_s_low"] < 100 * 243
    assert table.loc[5, "cpu_s_high"] == 100 * 300           # górne oszacowanie: pełny limit
