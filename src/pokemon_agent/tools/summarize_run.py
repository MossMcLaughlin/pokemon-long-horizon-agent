"""Compact run summary: `uv run python -m pokemon_agent.tools.summarize_run <run_dir>`."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def summarize(run_dir: str | Path, tail: int = 8) -> str:
    d = Path(run_dir)
    manifest = json.loads((d / "manifest.json").read_text()) if (d / "manifest.json").exists() else {}
    summary = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else {}
    events = [json.loads(line) for line in (d / "events.jsonl").read_text().splitlines() if line.strip()]
    kinds = Counter(e["kind"] for e in events)
    actions = [e for e in events if e["kind"] == "action"]
    terminations = Counter(e.get("termination") for e in actions)
    calls = [e for e in events if e["kind"] == "model_call"]
    tokens = sum((e.get("prompt_tokens") or 0) + (e.get("completion_tokens") or 0) for e in calls)
    costs = [e.get("cost_usd") for e in calls]
    cost = sum(c for c in costs if c is not None)
    unknown_cost = sum(1 for c in costs if c is None)

    lines = [
        f"run {manifest.get('run_id', d.name)} | label {manifest.get('label', '?')} | "
        f"status {summary.get('status', 'running?')} {summary.get('reason', '')}".rstrip(),
        f"wall {summary.get('wall_s', '?')}s | events {len(events)} " + " ".join(f"{k}={v}" for k, v in sorted(kinds.items())),
        "actions: " + (" ".join(f"{k}={v}" for k, v in terminations.most_common()) or "none"),
        f"model calls {len(calls)} | tokens {tokens} | cost ${cost:.4f}" + (f" (+{unknown_cost} unknown)" if unknown_cost else ""),
        "counters: " + json.dumps(summary.get("counters", {}), sort_keys=True),
    ]
    answered = Counter((e.get("role"), e.get("model")) for e in calls)
    lines.append("answered by: " + "; ".join(f"{role} {model} ×{n}" for (role, model), n in answered.most_common()))
    skipped = Counter(s.split(":")[0] for e in calls for s in e.get("skipped") or ())
    if skipped:
        lines.append("fallbacks (model skipped: reason): " + "; ".join(f"{k} ×{n}" for k, n in skipped.most_common()))
    problems = [e for e in events if e["kind"] in ("error", "model_error", "invalid_reply")]
    if problems:
        lines.append(f"problems ({len(problems)}):")
        lines += [f"  #{e['seq']} {e['kind']}: {str(e.get('detail', ''))[:120]}" for e in problems[-tail:]]
    milestones = [e for e in events if e["kind"] == "milestone"]
    if milestones:
        lines.append(f"milestones ({len(milestones)}):")
        lines += [f"  decision {e['decision']}: " + (f"[code] {e['title']}" if e.get("source") == "code"
                                                       else f"{e['text']!r} {e['status']}")
                  + (f" ({e['verified_by']})" if e.get("verified_by") and e.get("source") != "code" else "")
                  for e in milestones]
    lines.append(f"last {min(tail, len(actions))} actions:")
    lines += [f"  #{e['seq']} {e.get('mode')} {e.get('action')} -> {e.get('termination')}:{e.get('reason')}"
              for e in actions[-tail:]]
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -m pokemon_agent.tools.summarize_run <run_dir>")
    print(summarize(sys.argv[1]))
