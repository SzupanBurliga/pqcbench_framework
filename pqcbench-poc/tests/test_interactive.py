from pqcbench import interactive


def test_interactive_runs_selected_methods_and_writes_plots(tmp_path):
    answers = iter(["3", "1,2", "6,8", "1", "1", "30"])  # rodzina nr 3, 2 metody, rozmiary, 1x1, limit
    out = interactive.interactive(input_fn=lambda _p: next(answers), out_root=tmp_path)
    assert (out / "runs.csv").exists() and (out / "plot.png").exists() and (out / "summary.csv").exists()
    assert (out / "figures" / "sd_success.png").exists() and (out / "summary_all.md").exists()
