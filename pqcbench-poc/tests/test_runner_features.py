"""Wznawianie, równoległość, wczesne przerwanie, konfiguracja i metadane."""

import json
import os

import pandas as pd
import pytest

from pqcbench import cli
from pqcbench.config import groups_of, load_config
from pqcbench.meta import write_meta
from pqcbench.results import RunWriter
from pqcbench.runner import load_done, run_experiment, run_key, run_single
from pqcbench.core import get_problem


def go(tmp_path, **kw):
    writer = RunWriter(tmp_path / "runs.csv")
    args = dict(instances=2, repetitions=2, timeout=30, seed=1, on_row=writer.write,
                existing=load_done(tmp_path / "runs.csv"))
    args.update(kw)
    return run_experiment("lwe", args.pop("attacks", ["lwe-primal-lll"]), args.pop("grid", {"n": [6, 8]}),
                          **args)


def test_resume_skips_finished_runs_and_completes_the_rest(tmp_path):
    first = go(tmp_path, repetitions=1)
    assert len(first) == 2 * 2 * 1
    assert go(tmp_path, repetitions=1) == []                 # nic do zrobienia
    more = go(tmp_path, repetitions=2)                       # dochodzi powtórzenie 1
    assert len(more) == 2 * 2 * 1
    runs = pd.read_csv(tmp_path / "runs.csv")
    assert len(runs) == 8
    assert not runs.duplicated(["attack", "size", "instance", "repetition", "instance_seed"]).any()


def test_run_key_matches_csv_rows(tmp_path):
    rows = go(tmp_path, repetitions=1)
    assert {run_key(r) for r in rows} == {run_key(r) for r in load_done(tmp_path / "runs.csv")}


def test_parallel_jobs_give_same_runs_as_sequential(tmp_path):
    a = run_experiment("lwe", ["lwe-primal-lll"], {"n": [6, 8]}, instances=2, repetitions=2,
                       timeout=30, seed=1, jobs=1)
    b = run_experiment("lwe", ["lwe-primal-lll"], {"n": [6, 8]}, instances=2, repetitions=2,
                       timeout=30, seed=1, jobs=3)
    key = lambda r: (r["size"], r["instance"], r["repetition"], r["instance_seed"], r["ops"])
    assert sorted(map(key, a)) == sorted(map(key, b))


def test_children_run_single_threaded():
    instance = get_problem("lwe").generate({"n": 6}, seed=1)
    run_single("lwe-primal-lll", instance, timeout=30)
    assert os.environ["OMP_NUM_THREADS"] == os.environ["OPENBLAS_NUM_THREADS"] == "1"


def test_abort_after_timeouts_skips_rest_of_size(tmp_path):
    rows = go(tmp_path, attacks=["lwe-bruteforce"], grid={"n": [20]}, instances=2, repetitions=3,
              timeout=0.5, abort_after_timeouts=2)
    assert len(rows) == 2 and all(r["status"] == "timeout" for r in rows)
    assert {r["instance"] for r in rows} == {0, 1}            # najpierw różne instancje
    assert go(tmp_path, attacks=["lwe-bruteforce"], grid={"n": [20]}, instances=2, repetitions=3,
              timeout=0.5, abort_after_timeouts=2) == []     # wznowienie nie dobiera reszty


def test_stop_after_zero_sizes_drops_attack_on_larger_sizes():
    rows = run_experiment("lwe", ["lwe-primal-lll"], {"n": [70, 80, 90]}, instances=1,
                          repetitions=1, timeout=60, seed=1, stop_after_zero_sizes=1)
    assert [r["size"] for r in rows] == [70]


def test_params_seed_mode_gives_same_instances_for_same_size():
    a = run_experiment("lwe", ["lwe-primal-lll"], {"n": [6, 8]}, instances=1, repetitions=1,
                       timeout=30, seed=3, seed_mode="params")
    b = run_experiment("lwe", ["lwe-primal-lll"], {"n": [8]}, instances=1, repetitions=1,
                       timeout=30, seed=3, seed_mode="params")
    assert a[1]["instance_seed"] == b[0]["instance_seed"]


def test_config_groups_and_overrides(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({
        "problem": "lwe", "instances": 10, "repetitions": 10, "timeout": 300, "seed": 7,
        "groups": [{"name": "g", "attacks": ["lwe-primal-lll", "lwe-bdd-lll"],
                    "grid": {"n": [10, 20]}, "pilot_grid": {"n": [10]}}]}))
    config = load_config(path)
    final = groups_of(config)[0]
    assert (final.instances, final.repetitions, final.timeout, final.grid) == (10, 10, 300, {"n": [10, 20]})
    pilot = groups_of(config, pilot=True)[0]
    assert (pilot.instances, pilot.repetitions, pilot.timeout, pilot.grid) == (2, 2, 30, {"n": [10]})
    assert groups_of(config, instances=3, attacks=["lwe-bdd-lll"])[0].attacks == ["lwe-bdd-lll"]


def test_meta_json_describes_machine_and_appends(tmp_path):
    write_meta(tmp_path, {"command": "x"})
    write_meta(tmp_path, {"command": "y"})
    meta = json.loads((tmp_path / "meta.json").read_text())
    assert meta["machine"]["cpu"]["logical_cores"] >= 1
    assert meta["machine"]["python"] and "numpy" in meta["machine"]["packages"]
    assert [i["parameters"]["command"] for i in meta["invocations"]] == ["x", "y"]
    assert "hostname" not in json.dumps(meta).lower()


def test_run_config_end_to_end_and_resume(tmp_path, capsys):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({
        "problem": "lwe", "instances": 1, "repetitions": 1, "timeout": 30, "seed": 5,
        "groups": [{"name": "a", "attacks": ["lwe-primal-lll"], "grid": {"n": [6, 8]}},
                   {"name": "b", "attacks": ["lwe-bdd-lll"], "grid": {"n": [8]}}]}))
    out = tmp_path / "out"
    assert cli.main(["run-config", str(path), "--out", str(out), "--jobs", "2"]) == 0
    assert len(pd.read_csv(out / "runs.csv")) == 3
    assert (out / "meta.json").exists() and (out / "summary.csv").exists()
    cli.main(["run-config", str(path), "--out", str(out)])
    assert len(pd.read_csv(out / "runs.csv")) == 3            # wznowienie niczego nie dubluje


def test_default_out_is_wyniki_problem(tmp_path, monkeypatch):
    """Bez --out wynik ląduje w wyniki/<problem> (baza podmieniona na katalog tymczasowy)."""
    from pqcbench import paths
    monkeypatch.setattr(paths, "WYNIKI_DIR", tmp_path / "wyniki")
    assert cli.main(["run", "--problem", "lwe", "--grid", "n=6", "--attacks", "lwe-bruteforce",
                     "--instances", "1", "--repetitions", "1"]) == 0
    assert (tmp_path / "wyniki" / "lwe" / "runs.csv").exists()
    assert (tmp_path / "wyniki" / "lwe" / "meta.json").exists()


def test_default_paths_are_relative_to_project_not_cwd(tmp_path, monkeypatch):
    from pqcbench import paths
    monkeypatch.chdir(tmp_path)
    assert paths.default_out("sd").parts[-2:] == ("wyniki", "sd")
    assert paths.WYNIKI_DIR.parent == paths.PROJECT_DIR
    assert (paths.PROJECT_DIR / "pqcbench").is_dir()
    assert paths.comparison_out().name == "porownanie"
    assert paths.interactive_root().parts[-2:] == ("wyniki", "interaktywne")
