"""Run folder: manifest.json, events.jsonl, summary.json, milestones.jsonl. Counters are kept by code."""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path


class RunLog:
    def __init__(self, root: str | Path, manifest: dict, run_id: str | None = None):
        self.run_id = run_id or time.strftime("%Y%m%d-%H%M%S")
        self.dir = Path(root) / self.run_id
        self.dir.mkdir(parents=True, exist_ok=False)
        self.counters: Counter = Counter()
        self.started = time.time()
        self._seq = 0
        self._events = open(self.dir / "events.jsonl", "a", encoding="utf-8")
        (self.dir / "manifest.json").write_text(json.dumps(manifest | {"run_id": self.run_id}, indent=2))

    def event(self, kind: str, **data) -> None:
        self._seq += 1
        self._events.write(json.dumps({"seq": self._seq, "t": round(time.time() - self.started, 3),
                                       "kind": kind, **data}, default=str) + "\n")
        self._events.flush()

    def milestone(self, record: dict) -> None:
        with open(self.dir / "milestones.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, default=str) + "\n")
        self.event("milestone", **record)

    def count(self, name: str, n: int = 1) -> None:
        self.counters[name] += n

    def close(self, status: str, reason: str = "") -> dict:
        summary = {"run_id": self.run_id, "status": status, "reason": reason,
                   "wall_s": round(time.time() - self.started, 1), "counters": dict(self.counters)}
        (self.dir / "summary.json").write_text(json.dumps(summary, indent=2))
        self.event("run_end", status=status, reason=reason)
        self._events.close()
        return summary
