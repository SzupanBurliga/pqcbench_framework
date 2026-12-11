"""Metadane pomiaru (meta.json): na jakiej maszynie, z jakimi bibliotekami i parametrami.

Raport z pomiarów musi podawać, na czym mierzono, więc każde uruchomienie
`run` / `run-config` dopisuje wpis do `meta.json` w katalogu wyników.
Nie zapisujemy nazwy hosta ani użytkownika.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

PACKAGES = ("numpy", "pandas", "matplotlib", "fpylll", "cysignals", "passagemath-modules",
            "passagemath-singular", "passagemath-brial", "pycryptosat")


def cpu_info() -> dict:
    model, physical = None, set()
    logical = os.cpu_count()
    try:
        socket = None
        with open("/proc/cpuinfo") as handle:
            for line in handle:
                key, _, value = line.partition(":")
                key, value = key.strip(), value.strip()
                if key == "model name" and model is None:
                    model = value
                elif key == "physical id":
                    socket = value
                elif key == "core id":
                    physical.add((socket, value))
    except OSError:
        pass
    return {"model": model or platform.processor() or "nieznany",
            "logical_cores": logical,
            "physical_cores": len(physical) or None}


def ram_gib() -> float | None:
    try:
        with open("/proc/meminfo") as handle:
            for line in handle:
                if line.startswith("MemTotal:"):
                    return round(int(line.split()[1]) / 1024 / 1024, 2)
    except OSError:
        pass
    return None


def git_info(root: Path) -> dict:
    def git(*args: str) -> str | None:
        try:
            return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                                  timeout=10, check=True).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return None

    status = git("status", "--porcelain", "--untracked-files=no")
    return {"commit": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "dirty": bool(status) if status is not None else None}


def package_versions() -> dict:
    versions = {}
    for name in PACKAGES:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def machine_info() -> dict:
    root = Path(__file__).resolve().parent.parent
    return {
        "cpu": cpu_info(),
        "ram_gib": ram_gib(),
        "system": f"{platform.system()} {platform.release()}",
        "python": sys.version.split()[0],
        "packages": package_versions(),
        "git": git_info(root),
    }


def write_meta(out_dir: str | Path, parameters: dict) -> Path:
    """Dopisuje wpis o bieżącym uruchomieniu do `meta.json` w `out_dir`.

    Informacje o maszynie są odświeżane przy każdym uruchomieniu (po
    wznowieniu na innej maszynie widać zmianę); lista `invocations` rośnie.
    """
    path = Path(out_dir) / "meta.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    previous = []
    if path.exists():
        try:
            previous = json.loads(path.read_text(encoding="utf-8")).get("invocations", [])
        except (OSError, json.JSONDecodeError):
            previous = []
    entry = {"started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "machine": machine_info(), "parameters": parameters}
    document = {"machine": entry["machine"], "invocations": previous + [
        {"started_utc": entry["started_utc"], "parameters": parameters,
         "git": entry["machine"]["git"]}]}
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False, default=str) + "\n",
                    encoding="utf-8")
    return path
