"""Coordinated checkpoints (spec §10): emulator + agent + runtime + metrics in one folder.

Written at a safe action boundary (between decisions). The folder is built under a
temporary name, renamed into place, and `manifest.json` is written last: a folder
without a manifest is incomplete and is never restored. Existing checkpoints are
never overwritten. Restore loads the emulator and the matching agent state together;
the Runner bumps the epoch, so observations from before the restore are stale.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import time
from importlib.metadata import version
from pathlib import Path

from pokemon_agent.runner import Runner

FORMAT = 1
FILES = ("emulator.state", "agent.json", "runtime.json", "metrics.json")


class CheckpointError(Exception):
    pass


def write(root: str | Path, name: str, runner: Runner, agent: dict, metrics: dict) -> Path:
    """Write checkpoint `root/name`. Raises FileExistsError if it already exists."""
    final = Path(root) / name
    if final.exists():
        raise FileExistsError(final)
    tmp = final.with_name(f".{name}.tmp")
    shutil.rmtree(tmp, ignore_errors=True)  # leftover of a failed write; never a committed checkpoint
    tmp.mkdir(parents=True)
    runner.save_state(tmp / "emulator.state")
    runtime = {"format": FORMAT, "rom_sha1": runner.rom_sha1, "pyboy": version("pyboy"),
               "python": platform.python_version(), "epoch": runner.epoch, "step": runner.step,
               "frame_count": runner.capture().frame_count}
    for fname, data in (("agent.json", agent), ("runtime.json", runtime), ("metrics.json", metrics)):
        (tmp / fname).write_text(json.dumps(data, indent=1, default=str))
    os.replace(tmp, final)
    _write_json(final / "manifest.json", {"format": FORMAT, "files": list(FILES), "created": time.time()})
    return final


def load(path: str | Path, runner: Runner) -> tuple[dict, dict, dict]:
    """Restore emulator state; returns (agent, metrics, runtime) dicts. Validates first."""
    path = Path(path)
    if not (path / "manifest.json").exists():
        raise CheckpointError(f"incomplete checkpoint (no manifest): {path}")
    manifest = json.loads((path / "manifest.json").read_text())
    if manifest.get("format") != FORMAT:
        raise CheckpointError(f"unknown checkpoint format {manifest.get('format')}")
    missing = [f for f in FILES if not (path / f).exists()]
    if missing:
        raise CheckpointError(f"checkpoint missing {missing}")
    runtime = json.loads((path / "runtime.json").read_text())
    if runtime["rom_sha1"] != runner.rom_sha1:
        raise CheckpointError(f"checkpoint is for ROM {runtime['rom_sha1']}, not {runner.rom_sha1}")
    agent = json.loads((path / "agent.json").read_text())
    metrics = json.loads((path / "metrics.json").read_text())
    runner.load_state(path / "emulator.state")
    return agent, metrics, runtime


def _write_json(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    os.replace(tmp, path)
