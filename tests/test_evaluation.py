"""Run reports and comparisons (evaluation.py) on synthetic run folders."""

import json

from pokemon_agent import evaluation


def _milestone(mid, title, decision, calls, tokens=1000, cost=0.0, wall=1.0):
    return {"id": mid, "title": title, "decision": decision, "status": "confirmed",
            "stats": {"decision": decision, "model_calls": calls, "prompt_tokens": tokens, "completion_tokens": 10,
                      "cost_usd": cost, "wall_time_min": wall, "game_time_min": wall, "party": ["SQUIRTLE L5"]}}


def _session(runs, sid, name, counters, milestones, events, before=None, end=None):
    d = runs / sid
    d.mkdir(parents=True)
    (d / "manifest.json").write_text(json.dumps({"run_name": name, "label": "AUTONOMOUS-NEW", "code_commit": "abc",
                                                 "models": {"plan": "p:free", "choose": "c:free"},
                                                 "counters_before": before or {}}))
    (d / "summary.json").write_text(json.dumps({"status": "stopped", "reason": "CallBudgetExhausted",
                                                "wall_s": 60, "counters": counters}))
    (d / "benchmark.json").write_text(json.dumps({"milestones": milestones, "end": end}))
    (d / "events.jsonl").write_text("\n".join(json.dumps(e) for e in events) + "\n")


def _runs(tmp_path):
    runs = tmp_path / "runs"
    calls = [{"kind": "model_call", "role": "plan", "latency_s": 2, "trigger": "your active goal \"x\" has had no "
              "progress for 31 decisions"}, {"kind": "model_call", "role": "choose", "latency_s": 1},
             {"kind": "action", "termination": "completed"}, {"kind": "invalid_reply"}]
    _session(runs, "20261119-100000", "RUN050", {"model_calls": 100, "calls_plan": 20, "actions_attempted": 150,
                                                  "prompt_tokens": 50000, "wall_ms": 600000},
             [_milestone("starter", "Got a starter Pokémon", 50, 40)], calls)
    _session(runs, "20261119-110000", "RUN050", {"model_calls": 100, "calls_plan": 20, "actions_attempted": 150,
                                                  "prompt_tokens": 50000, "wall_ms": 600000},
             [_milestone("starter", "Got a starter Pokémon", 50, 40),
              _milestone("town_viridian_city", "Reached VIRIDIAN CITY", 250, 160)], calls,
             end={"party": ["SQUIRTLE L8"], "battles": {"wild won": 3}, "maps_known": 9})
    _session(runs, "20261119-120000", "RUN051", {"model_calls": 120, "actions_attempted": 300},
             [_milestone("starter", "Got a starter Pokémon", 30, 20),
              _milestone("town_viridian_city", "Reached VIRIDIAN CITY", 120, 80)], calls[:2])
    _session(runs, "20261119-130000", "TEST-X", {"model_calls": 5}, [], [])
    return runs


def test_a_run_is_all_its_sessions_with_progress_and_effort(tmp_path):
    runs = _runs(tmp_path)
    run = evaluation.load("RUN050", runs)
    m = evaluation.metrics(run)
    assert [s["session"] for s in run["sessions"]] == ["20261119-100000", "20261119-110000"]
    assert (m["ladder_reached"], m["furthest"], m["model_calls"], m["decisions"]) == (2, "Reached VIRIDIAN CITY", 200, 300)
    assert (m["calls_per_ladder_milestone"], m["stuck_reviews"], m["invalid_reply_rate"]) == (100, 2, 0.01)
    rows = evaluation._ladder_rows(run)
    assert [(r["id"], r["calls_since"]) for r in rows] == [("starter", 40), ("town_viridian_city", 120)]
    text = evaluation.report_md(run)
    assert "2 of 24 story milestones; furthest: Reached VIRIDIAN CITY" in text and "SQUIRTLE L8" in text


def test_compare_two_runs_milestone_by_milestone(tmp_path):
    runs = _runs(tmp_path)
    text = evaluation.compare_md(evaluation.load("RUN050", runs), evaluation.load("RUN051", runs))
    assert "At the furthest shared milestone (Reached VIRIDIAN CITY): RUN050 160 calls, RUN051 80 calls (-50%)" in text
    assert "| Got a starter Pokémon | 40 / 1,010 / 1.0 | 20 / 1,010 / 1.0 | -50% |" in text


def test_leaderboard_lists_official_runs_furthest_first_and_reports_are_written(tmp_path):
    runs = _runs(tmp_path)
    board = evaluation.leaderboard_md(runs)
    assert board.index("RUN051") < board.index("RUN050") and "TEST-X" not in board  # same progress, fewer calls
    path = evaluation.write_report("RUN050", runs, tmp_path / "reports")
    assert path.read_text().startswith("# RUN050")
    assert json.loads((tmp_path / "reports" / "RUN050.json").read_text())["metrics"]["ladder_reached"] == 2


def test_missing_early_sessions_are_counted_from_the_manifest(tmp_path):
    runs = tmp_path / "runs"
    _session(runs, "20261119-100000", "RUN052", {"model_calls": 10}, [], [], before={"model_calls": 90})
    run = evaluation.load("RUN052", runs)
    assert evaluation.metrics(run)["model_calls"] == 100
    assert "Earlier sessions' folders are missing: their 90 calls" in evaluation.report_md(run)


def test_report_and_compare_commands(tmp_path, capsys):
    from pokemon_agent.cli import main
    runs, out = _runs(tmp_path), tmp_path / "reports"
    assert main(["report", "--all", "--runs-dir", str(runs), "--reports-dir", str(out)]) == 0
    assert (out / "LEADERBOARD.md").exists() and (out / "RUN050.md").exists() and (out / "TEST-X.md").exists()
    assert main(["compare", "RUN050", "RUN051", "--runs-dir", str(runs), "--reports-dir", str(out)]) == 0
    assert (out / "compare-RUN050-vs-RUN051.md").read_text().startswith("# RUN050 vs RUN051")
