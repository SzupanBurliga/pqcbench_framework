"""Konfiguracja pomiarów w plikach JSON (`experiments/*.json`).

Format:

{
  "problem": "lwe",
  "description": "...",
  "instances": 10, "repetitions": 10, "timeout": 300, "seed": 2025,
  "abort_after_timeouts": 10,          # opcjonalnie, zob. run_experiment
  "stop_after_zero_sizes": 1,          # opcjonalnie
  "pilot": {"instances": 2, "repetitions": 2, "timeout": 30},   # dla --pilot
  "groups": [
    {"name": "fast", "attacks": ["lwe-primal-lll", ...],
     "grid": {"n": [20, 30], "q": [97]},          # siatka pełna
     "pilot_grid": {"n": [20, 30], "q": [97]},    # siatka próbna (opcjonalnie)
     "instances": 10, "repetitions": 10, "timeout": 300}   # nadpisania (opcjonalnie)
  ],
  "estimate": {...}                    # szacowany czas, tylko informacyjnie
}

Grupy pozwalają dać szybkim i wolnym metodom osobne siatki rozmiarów.
Ziarna instancji zależą od parametrów (seed_mode "params"), więc ten sam
rozmiar ma te same instancje we wszystkich grupach.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

FINAL = {"instances": 10, "repetitions": 10, "timeout": 300.0, "seed": 2025}
PILOT = {"instances": 2, "repetitions": 2, "timeout": 30.0}


@dataclass
class Group:
    name: str
    attacks: list[str]
    grid: dict[str, list]
    instances: int
    repetitions: int
    timeout: float


def load_config(path: str | Path) -> dict:
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    for key in ("problem", "groups"):
        if key not in config:
            raise SystemExit(f"{path}: brak pola '{key}'")
    return config


def groups_of(config: dict, pilot: bool = False, instances: int | None = None,
              repetitions: int | None = None, timeout: float | None = None,
              attacks: list[str] | None = None) -> list[Group]:
    """Grupy gotowe do uruchomienia; flagi z wiersza poleceń nadpisują plik."""
    base = {**FINAL, **{k: config[k] for k in FINAL if k in config}}
    if pilot:
        base.update({**PILOT, **config.get("pilot", {})})
    result = []
    for group in config["groups"]:
        grid = group["pilot_grid"] if pilot and "pilot_grid" in group else group["grid"]
        chosen = [a for a in group["attacks"] if not attacks or a in attacks]
        if not chosen:
            continue
        result.append(Group(
            name=group.get("name", "group"),
            attacks=chosen,
            grid={k: list(v) for k, v in grid.items()},
            instances=int(instances or (base["instances"] if pilot else group.get("instances", base["instances"]))),
            repetitions=int(repetitions or (base["repetitions"] if pilot else group.get("repetitions", base["repetitions"]))),
            timeout=float(timeout or (base["timeout"] if pilot else group.get("timeout", base["timeout"]))),
        ))
    return result
