from pqcbench import interactive


def test_interactive_runs_selected_methods_and_writes_plots(tmp_path):
    keys = iter(["3",            # rodzina nr 3 (sd), od razu bez Entera
                 "n", "1", "2",  # żadna metoda, potem dwie pierwsze
                 "\r"])          # Enter zatwierdza wybór
    lines = iter(["6,8", "1", "1", "30", ""])  # rozmiary, instancje, powtórzenia, limit, Enter = start
    out = interactive.interactive(key_fn=lambda: next(keys), line_fn=lambda _p: next(lines),
                                  out_root=tmp_path)
    assert (out / "runs.csv").exists() and (out / "plot.png").exists()
    assert (out / "figures" / "sd_success.png").exists() and (out / "summary_all.md").exists()


def test_enter_with_nothing_selected_is_refused_until_something_is_chosen(monkeypatch):
    keys = iter(["n", "\r", "1", "\r"])
    chosen = interactive.choose_attacks("sd", lambda: next(keys))
    assert len(chosen) == 1
