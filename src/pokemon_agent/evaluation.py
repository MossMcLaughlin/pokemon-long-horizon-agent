"""Run evaluation: one report per run (all its sessions), a comparison of two runs, and a leaderboard of all runs.

Reads only what runs recorded (`runs/<session>/manifest.json`, `summary.json`, `benchmark.json`, `events.jsonl`),
never the game. A run is every session whose manifest has the same run name (RUN010 = its first session plus each
resume); a session without a run name is a run of its own. The project's aim is to beat the game efficiently, so the
report puts progress first (the story milestones of `LADDER` reached, checked by code: benchmark.py), then what it
cost to get there (calls, tokens, USD, time, per milestone and between milestones), then how the agent behaved
(reliability, stuck signals, action outcomes). `write_report` runs at the end of every `pokemon-agent run`.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

# story milestones in the usual order of the game (towns and badges in between can come in another order)
LADDER = ("starter", "first_trainer_win", "town_viridian_city", "parcel_received", "parcel_delivered", "pokedex",
          "town_pewter_city", "badge_boulderbadge", "town_cerulean_city", "badge_cascadebadge", "town_vermilion_city",
          "badge_thunderbadge", "town_lavender_town", "town_celadon_city", "badge_rainbowbadge", "town_fuchsia_city",
          "badge_soulbadge", "town_saffron_city", "badge_marshbadge", "town_cinnabar_island", "badge_volcanobadge",
          "badge_earthbadge", "town_indigo_plateau", "hall_of_fame")
TRIGGERS = (("stuck_reviews", "has had no progress for"), ("goals_parked", "code marked it blocked"),
            ("picker_reports", "the action picker reports"), ("nothing_new", "nothing new reached for"),
            ("plan_finished", "every move of your plan has been carried out"),
            ("new_conversation", "a new conversation just ended"), ("battle_ended", "a battle just ended"),
            ("new_map", "arrived on a map for the first time"))


def _json(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def sessions(name: str, runs_dir: str | Path = "runs") -> list[Path]:
    """Session folders of run `name`, oldest first (a session id is its start time)."""
    out = []
    for d in sorted(Path(runs_dir).iterdir()) if Path(runs_dir).is_dir() else []:
        m = _json(d / "manifest.json")
        if m is not None and (m.get("run_name") or d.name) == name:
            out.append(d)
    return out


def run_names(runs_dir: str | Path = "runs") -> list[str]:
    """Every named run (RUN001, ...), in order of first session."""
    seen = []
    for d in sorted(Path(runs_dir).iterdir()) if Path(runs_dir).is_dir() else []:
        m = _json(d / "manifest.json")
        if m and m.get("run_name") and m["run_name"] not in seen:
            seen.append(m["run_name"])
    return seen


def _events(d: Path):
    try:
        with open(d / "events.jsonl") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)
    except OSError:
        return


def load(name: str, runs_dir: str | Path = "runs") -> dict:
    """Everything the report needs about run `name`: sessions, milestones (first time each was reached, with the
    run's cumulative numbers then), cumulative totals, and behaviour counted from the events."""
    dirs = sessions(name, runs_dir)
    if not dirs:
        raise FileNotFoundError(f"no sessions of run {name!r} in {runs_dir}")
    milestones: dict = {}
    totals: Counter = Counter()
    behaviour: Counter = Counter()
    actions: Counter = Counter()
    latency: dict = {}
    per_session, end = [], None
    first = _json(dirs[0] / "manifest.json", {})
    before = first.get("counters_before") or {}  # sessions whose folders are gone (resumed, not a new game)
    totals += Counter({k: v for k, v in before.items() if isinstance(v, (int, float))})
    for d in dirs:
        manifest, summary = _json(d / "manifest.json", {}), _json(d / "summary.json", {})
        bench = _json(d / "benchmark.json")
        counters = summary.get("counters", {})
        totals += Counter({k: v for k, v in counters.items() if isinstance(v, (int, float))})
        if bench:
            for rec in bench.get("milestones", []):
                milestones.setdefault(rec["id"], rec | {"session": d.name})
            end = bench.get("end") or end
        for e in _events(d):
            if e["kind"] == "model_call":
                latency.setdefault(e.get("role", "?"), []).append(e.get("latency_s") or 0)
                behaviour["fallback_answers"] += bool(e.get("skipped"))
                behaviour["plans_cut_off"] += bool(e.get("cut_off")) and e.get("role") == "plan"
                trigger = str(e.get("trigger") or "")
                for key, text in TRIGGERS:
                    behaviour[key] += text in trigger
            elif e["kind"] == "action":
                actions[e.get("termination", "?")] += 1
            elif e["kind"] in ("invalid_reply", "model_error", "plan_error", "plan_move_direct"):
                behaviour[e["kind"] + "s"] += 1
        per_session.append({"session": d.name, "label": manifest.get("label"), "code": manifest.get("code_commit"),
                            "models": manifest.get("models", {}), "start": manifest.get("resumed_from")
                            or manifest.get("start_state"), "status": summary.get("status", "running?"),
                            "reason": summary.get("reason", ""), "calls": counters.get("model_calls", 0),
                            "wall_min": round(summary.get("wall_s", 0) / 60, 1)})
    return {"name": name, "sessions": per_session, "missing_before": dict(before), "milestones": milestones, "totals": dict(totals),
            "behaviour": dict(behaviour), "actions": dict(actions), "end": end,
            "latency_s": {role: round(sum(v) / len(v), 2) for role, v in latency.items() if v}}


def metrics(run: dict) -> dict:
    """Flat numbers for one run (the comparison's rows)."""
    t, b, a = run["totals"], run["behaviour"], run["actions"]
    calls = t.get("model_calls", 0)
    reached = [m for m in LADDER if m in run["milestones"]]
    n_actions = t.get("actions_attempted") or sum(a.values())  # the counter includes sessions whose folders are gone
    furthest = max(reached, key=lambda m: run["milestones"][m]["stats"]["model_calls"], default=None)
    out = {
        "ladder_reached": len(reached),
        "furthest": run["milestones"][furthest]["title"] if furthest else "none",
        "milestones_reached": len(run["milestones"]),
        "sessions": len(run["sessions"]),
        "decisions": n_actions,
        "model_calls": calls,
        "plan_calls": t.get("calls_plan", t.get("plan_calls", 0)),
        "choose_calls": t.get("calls_choose", 0),
        "prompt_tokens": t.get("prompt_tokens", 0),
        "completion_tokens": t.get("completion_tokens", 0),
        "cost_usd": round(t.get("cost_usd", 0.0), 4),
        "wall_hours": round(t.get("wall_ms", 0) / 3_600_000, 2),
        "game_hours": round(t.get("frames", 0) / 60 / 3600, 2),
        "steps": t.get("steps_confirmed", 0),
        "calls_per_ladder_milestone": round(calls / len(reached), 1) if reached else None,
        "tokens_per_call": round((t.get("prompt_tokens", 0) + t.get("completion_tokens", 0)) / calls) if calls else None,
        "decisions_per_call": round(n_actions / calls, 2) if calls else None,
        "steps_per_call": round(t.get("steps_confirmed", 0) / calls, 2) if calls else None,
        "seconds_per_call": round(t.get("wall_ms", 0) / 1000 / calls, 1) if calls else None,
        "invalid_reply_rate": round(b.get("invalid_replys", 0) / calls, 3) if calls else None,
        "fallback_answers": b.get("fallback_answers", 0),
        "model_errors": b.get("model_errors", 0) + b.get("plan_errors", 0),
        "plan_moves_direct": b.get("plan_move_directs", 0),
        "stuck_reviews": b.get("stuck_reviews", 0),
        "goals_parked": b.get("goals_parked", 0),
        "options_withheld": t.get("options_withheld", 0),
        "actions_completed_share": round(a.get("completed", 0) / sum(a.values()), 3) if a else None,
    }
    if run["end"]:
        out["battles"] = run["end"].get("battles", {})
        out["party"] = ", ".join(run["end"].get("party", []))
        out["maps_known"] = run["end"].get("maps_known")
    return out


def _ladder_rows(run: dict) -> list[dict]:
    """Ladder milestones reached, in the order reached, with the effort spent since the previous one."""
    rows, prev = [], {"model_calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0.0,
                      "wall_time_min": 0.0, "decision": 0}
    reached = sorted((run["milestones"][m] for m in LADDER if m in run["milestones"]),
                     key=lambda r: r["stats"]["model_calls"])
    for rec in reached:
        s = rec["stats"]
        rows.append({"id": rec["id"], "title": rec["title"], "decision": rec["decision"], "calls": s["model_calls"],
                     "tokens": s["prompt_tokens"] + s["completion_tokens"], "cost_usd": s["cost_usd"],
                     "wall_min": s["wall_time_min"], "game_min": s["game_time_min"],
                     "calls_since": s["model_calls"] - prev["model_calls"], "party": ", ".join(s.get("party", []))})
        prev = s
    return rows


def _fmt(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:,.4f}".rstrip("0").rstrip(".") if abs(v) < 1 else f"{v:,.2f}".rstrip("0").rstrip(".")
    if isinstance(v, int):
        return f"{v:,}"
    if isinstance(v, dict):
        return ", ".join(f"{k} {n}" for k, n in v.items()) or "–"
    return str(v)


def report_md(run: dict) -> str:
    m = metrics(run)
    models = sorted({f"{role}: {model}" for s in run["sessions"] for role, model in (s["models"] or {}).items()
                     if role in ("plan", "choose")})
    lines = [f"# {run['name']}", "",
             f"**Progress:** {m['ladder_reached']} of {len(LADDER)} story milestones; furthest: {m['furthest']}.  ",
             f"**Effort:** {_fmt(m['model_calls'])} model calls ({_fmt(m['plan_calls'])} plan), "
             f"{_fmt(m['prompt_tokens'] + m['completion_tokens'])} tokens, ${m['cost_usd']:.4f}, "
             f"{_fmt(m['wall_hours'])} h wall, {_fmt(m['game_hours'])} h game time, {len(run['sessions'])} session(s).  ",
             "**Models:** " + "; ".join(models), ""]
    if run.get("missing_before"):
        lines += [f"Started from a checkpoint with {run['missing_before'].get('model_calls', 0):,} calls already made "
                  f"({run['sessions'][0]['start']}: another run's, or sessions whose folders are gone): they are in "
                  "the totals and milestones, not in the behaviour counts below.", ""]
    lines += ["## Story milestones", "",
              "| Milestone | Decision | Calls | Calls since previous | Tokens | Cost (USD) | Wall (min) | Party |",
              "|---|---|---|---|---|---|---|---|"]
    for r in _ladder_rows(run):
        lines.append(f"| {r['title']} | {r['decision']} | {_fmt(r['calls'])} | {_fmt(r['calls_since'])} "
                     f"| {_fmt(r['tokens'])} | {r['cost_usd']:.4f} | {r['wall_min']} | {r['party']} |")
    other = [r for k, r in run["milestones"].items() if k not in LADDER]
    if other:
        lines += ["", "Other milestones: " + "; ".join(f"{r['title']} (#{r['decision']}, {r['stats']['model_calls']} "
                                                       "calls)" for r in sorted(other, key=lambda r: r["decision"]))]
    lines += ["", "## Efficiency and behaviour", "", "| Metric | Value |", "|---|---|"]
    for key in ("decisions", "steps", "calls_per_ladder_milestone", "tokens_per_call", "decisions_per_call",
                "steps_per_call", "seconds_per_call", "invalid_reply_rate", "fallback_answers", "model_errors",
                "plan_moves_direct", "stuck_reviews", "goals_parked", "options_withheld", "actions_completed_share",
                "battles", "maps_known", "party"):
        if key in m:
            lines.append(f"| {key.replace('_', ' ')} | {_fmt(m[key])} |")
    lines.append(f"| average latency (s) | {_fmt(run['latency_s'])} |")
    lines.append(f"| action outcomes | {_fmt(dict(Counter(run['actions']).most_common()))} |")
    lines += ["", "## Sessions", "", "| Session | Label | Code | Calls | Wall (min) | Ended |", "|---|---|---|---|---|---|"]
    for s in run["sessions"]:
        lines.append(f"| `{s['session']}` | {s['label']} | {s['code']} | {s['calls']} | {s['wall_min']} "
                     f"| {s['status']} {s['reason']} |")
    return "\n".join(lines) + "\n"


def compare_md(a: dict, b: dict) -> str:
    """Two runs side by side: progress first, then the effort per shared milestone, then every metric."""
    ma, mb = metrics(a), metrics(b)
    ra = {r["id"]: r for r in _ladder_rows(a)}
    rb = {r["id"]: r for r in _ladder_rows(b)}
    lines = [f"# {a['name']} vs {b['name']}", "",
             f"**Progress:** {a['name']} {ma['ladder_reached']} story milestones (furthest: {ma['furthest']}); "
             f"{b['name']} {mb['ladder_reached']} (furthest: {mb['furthest']}).", ""]
    shared = [m for m in LADDER if m in ra and m in rb]
    if shared:
        last = shared[-1]
        da, db = ra[last]["calls"], rb[last]["calls"]
        lines += [f"At the furthest shared milestone ({ra[last]['title']}): {a['name']} {da:,} calls, {b['name']} "
                  f"{db:,} calls ({_change(da, db)}).", ""]
    lines += ["## Story milestones (cumulative calls / tokens / wall minutes)", "",
              f"| Milestone | {a['name']} | {b['name']} | Calls change |", "|---|---|---|---|"]
    for mid in LADDER:
        if mid in ra or mid in rb:
            cell = lambda r: (f"{r['calls']:,} / {r['tokens']:,} / {r['wall_min']}" if r else "not reached")  # noqa: E731
            change = _change(ra[mid]["calls"], rb[mid]["calls"]) if mid in ra and mid in rb else "–"
            title = (ra.get(mid) or rb.get(mid))["title"]
            lines.append(f"| {title} | {cell(ra.get(mid))} | {cell(rb.get(mid))} | {change} |")
    lines += ["", "## All metrics", "", f"| Metric | {a['name']} | {b['name']} |", "|---|---|---|"]
    for key in list(dict.fromkeys(list(ma) + list(mb))):
        lines.append(f"| {key.replace('_', ' ')} | {_fmt(ma.get(key))} | {_fmt(mb.get(key))} |")
    models = lambda r: "; ".join(sorted({f"{k}: {v}" for s in r["sessions"] for k, v in (s["models"] or {}).items()  # noqa: E731
                                         if k in ("plan", "choose")}))
    codes = lambda r: ", ".join(dict.fromkeys(str(s["code"]) for s in r["sessions"]))  # noqa: E731
    lines += ["", f"Models: {a['name']}: {models(a)}. {b['name']}: {models(b)}.  ",
              f"Code: {a['name']}: {codes(a)}. {b['name']}: {codes(b)}."]
    return "\n".join(lines) + "\n"


def _change(old, new) -> str:
    if not old:
        return "–"
    pct = (new - old) / old * 100
    return f"{pct:+.0f}%"


OFFICIAL = re.compile(r"^RUN\d+$")  # official runs; tests resumed from their checkpoints carry their milestones


def leaderboard_md(runs_dir: str | Path = "runs") -> str:
    """Every official run (RUN001, ...), furthest first, then fewest calls."""
    rows = []
    for name in filter(OFFICIAL.match, run_names(runs_dir)):
        run = load(name, runs_dir)
        rows.append((metrics(run), run))
    rows.sort(key=lambda x: (-x[0]["ladder_reached"], x[0]["model_calls"]))
    lines = ["# Leaderboard", "", "| Run | Story milestones | Furthest | Calls | Calls per milestone | Tokens | Cost (USD) "
             "| Wall (h) | Planner | Picker |", "|---|---|---|---|---|---|---|---|---|---|"]
    for m, run in rows:
        models = run["sessions"][-1]["models"] or {}
        lines.append(f"| {run['name']} | {m['ladder_reached']} | {m['furthest']} | {m['model_calls']:,} "
                     f"| {_fmt(m['calls_per_ladder_milestone'])} | {m['prompt_tokens'] + m['completion_tokens']:,} "
                     f"| {m['cost_usd']:.4f} | {m['wall_hours']} | {models.get('plan', '–')} | {models.get('choose', '–')} |")
    return "\n".join(lines) + "\n"


def write_report(name: str, runs_dir: str | Path = "runs", out_dir: str | Path = "reports") -> Path:
    """reports/<name>.md and reports/<name>.json (metrics, milestones, sessions); returns the .md path."""
    run = load(name, runs_dir)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w.-]", "_", name)
    (out / f"{safe}.json").write_text(json.dumps({"metrics": metrics(run), "ladder": _ladder_rows(run)} | run,
                                                 indent=2, default=str))
    (out / f"{safe}.md").write_text(report_md(run))
    return out / f"{safe}.md"
