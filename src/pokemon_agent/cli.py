"""Command line entry point: `pokemon-agent --help`."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path

DEFAULT_ROM = Path("roms/pokemon_blue.gb")
DEFAULT_NEWGAME = Path("fixtures/states/newgame.state")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pokemon-agent")
    parser.add_argument("--rom", type=Path, default=DEFAULT_ROM)
    sub = parser.add_subparsers(dest="command", required=True)

    setup = sub.add_parser("setup-newgame", help="INSTRUMENTED-FIXTURE: create the new-game state (A10)")
    setup.add_argument("--out", type=Path, default=DEFAULT_NEWGAME)
    setup.add_argument("--watch", action="store_true", help="show a real-time window")

    play = sub.add_parser("play", help="manual play in a window from a saved state (MANUAL/ASSISTED)")
    play.add_argument("--state", type=Path, default=DEFAULT_NEWGAME)
    play.add_argument("--save-to", type=Path, help="new file to save the final state to on close")

    run = sub.add_parser("run", help="agent episode from a saved state (goal: Play and beat Pokémon Blue)")
    run.add_argument("--state", type=Path, default=DEFAULT_NEWGAME)
    run.add_argument("--max-actions", type=int, default=50)
    run.add_argument("--max-calls", type=int, help="model call cap (also capped by the provider's free quota)")
    run.add_argument("--run-name", help="official run name (e.g. RUN001): kept in the state across resumes and in the "
                                        "benchmark report")
    run.add_argument("--resume", type=Path, help="continue from a checkpoint folder (emulator + agent memory)")
    run.add_argument("--checkpoints-dir", type=Path, default=Path("checkpoints"))
    run.add_argument("--label", help="episode label (default AUTONOMOUS-NEW, or AUTONOMOUS-CHECKPOINT with --resume)")
    run.add_argument("--goal", help="directed goal; only with --label TARGETED-AUTONOMY-TEST (M05)")
    run.add_argument("--models", type=Path, default=Path("config/models.toml"))
    run.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                     help="override one model-config value for this run, e.g. roles.choose.model=<id> (repeatable)")
    run.add_argument("--runs-dir", type=Path, default=Path("runs"))
    run.add_argument("--watch", action="store_true", help="show a real-time window")
    run.add_argument("--record", action="store_true", help="save video frames + decision panel (video.mp4 if ffmpeg)")
    run.add_argument("--verbose", action="store_true", help="print each model decision live")
    run.add_argument("--reports-dir", type=Path, default=Path("reports"))

    report = sub.add_parser("report", help="write reports/<RUN>.md and .json for a run (all its sessions), or the "
                                           "leaderboard of all named runs with --all")
    report.add_argument("run_name", nargs="?", help="e.g. RUN010 (a session id for an unnamed run)")
    report.add_argument("--all", action="store_true", help="every named run, then reports/LEADERBOARD.md")
    report.add_argument("--runs-dir", type=Path, default=Path("runs"))
    report.add_argument("--reports-dir", type=Path, default=Path("reports"))

    compare = sub.add_parser("compare", help="compare two runs: reports/compare-<A>-vs-<B>.md")
    compare.add_argument("run_a")
    compare.add_argument("run_b")
    compare.add_argument("--runs-dir", type=Path, default=Path("runs"))
    compare.add_argument("--reports-dir", type=Path, default=Path("reports"))
    return parser


def _commit() -> str:
    """The code version a run used (for the benchmark report)."""
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5)
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                               text=True, timeout=5).stdout.strip()
        return out.stdout.strip() + ("+uncommitted" if dirty else "") or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command in ("report", "compare"):
        return _report(args)
    from pokemon_agent.runner import Runner

    if args.command == "setup-newgame":
        from pokemon_agent.fixtures.setup_newgame import setup_newgame

        with Runner.open(args.rom, watch=args.watch) as runner:
            print(json.dumps(setup_newgame(runner, args.out)))
    elif args.command == "play":
        if args.save_to is not None and args.save_to.exists():
            raise SystemExit(f"refusing to overwrite {args.save_to}")
        with Runner.open(args.rom, watch=True) as runner:
            runner.load_state(args.state)
            res = runner.run_manual(args.save_to)
        print(json.dumps({"frames": res.frames, "saved_to": str(args.save_to) if args.save_to else None}))
    elif args.command == "run":
        return _run(args, Runner)
    return 0


def _report(args) -> int:
    from pokemon_agent import evaluation

    if args.command == "compare":
        a, b = evaluation.load(args.run_a, args.runs_dir), evaluation.load(args.run_b, args.runs_dir)
        args.reports_dir.mkdir(parents=True, exist_ok=True)
        out = args.reports_dir / f"compare-{a['name']}-vs-{b['name']}.md"
        out.write_text(evaluation.compare_md(a, b))
        print(out)
    elif args.all:
        for name in evaluation.run_names(args.runs_dir):
            print(evaluation.write_report(name, args.runs_dir, args.reports_dir))
        args.reports_dir.mkdir(parents=True, exist_ok=True)
        (args.reports_dir / "LEADERBOARD.md").write_text(evaluation.leaderboard_md(args.runs_dir))
        print(args.reports_dir / "LEADERBOARD.md")
    elif args.run_name:
        print(evaluation.write_report(args.run_name, args.runs_dir, args.reports_dir))
    else:
        raise SystemExit("give a run name, or --all")
    return 0


QUOTA_MARGIN = 2  # leave a couple of free requests for diagnosis
MIN_FREE_DISK_RECORD = 1 << 30  # a 60-decision recording is ~200 MB of frames


def _run(args, Runner) -> int:
    from pokemon_agent import benchmark, checkpoint, evaluation
    from pokemon_agent.agent import DIRECTED_LABEL, run_episode
    from pokemon_agent.environment import observe
    from pokemon_agent.state import GOAL, AgentState
    from pokemon_agent.models import Models
    from pokemon_agent.recording import ConsoleObserver, Recorder, TranscriptObserver, VideoObserver
    from pokemon_agent.runlog import RunLog

    label = args.label or ("AUTONOMOUS-CHECKPOINT" if args.resume else "AUTONOMOUS-NEW")
    if args.goal and label != DIRECTED_LABEL:
        raise SystemExit(f"--goal is only allowed with --label {DIRECTED_LABEL}")
    if args.record and shutil.disk_usage(args.runs_dir if Path(args.runs_dir).exists() else ".").free < MIN_FREE_DISK_RECORD:
        raise SystemExit("--record needs at least 1 GiB free disk space")
    models = Models.from_files(args.models)
    for setting in args.set:
        models.override(setting)
    if args.max_calls:
        models.max_calls = args.max_calls
    all_free = all(cfg["model"].endswith(":free") and all(f.endswith(":free") for f in cfg.get("fallback", []))
                   for cfg in models.config["roles"].values())
    quota = models.free_quota() if all_free else None  # the free daily quota only limits free models
    if quota:
        models.max_calls = min(models.max_calls or 10**9, quota["remaining"] - QUOTA_MARGIN)
        if models.max_calls <= 0:
            raise SystemExit(f"free model quota nearly used up today: {quota}")
    with Runner.open(args.rom, watch=args.watch) as runner:
        base: dict = {}
        if args.resume:
            agent_d, metrics, _ = checkpoint.load(args.resume, runner)
            state = AgentState.from_dict(agent_d)
            base = metrics.get("cumulative", {})
            models.spent_usd = float(base.get("cost_usd", 0.0))  # the spend cap covers the whole run, not one session
            start = {"resumed_from": str(args.resume)}
            if args.goal and args.goal != state.goal:  # a directed test from a main-run checkpoint (label checked
                # above): its own goal, its own to-do list and plan; the map memory and game notes are kept
                start["goal_replaced"] = state.goal
                state.goal, state.goals, state.plan, state.plan_parts = args.goal, [], "", {}
        else:
            runner.load_state(args.state)
            state = AgentState(goal=args.goal or GOAL)
            start = {"start_state": str(args.state)}
        if args.run_name:
            state.run_name = args.run_name
        if state.goal != GOAL and label != DIRECTED_LABEL:
            raise SystemExit(f"checkpoint has a directed goal; use --label {DIRECTED_LABEL}")
        goal = state.goal
        manifest = {"label": label, "goal": goal, "run_name": state.run_name, "code_commit": _commit(), **start,
                    "counters_before": base, "max_spend_usd": models.max_spend,
                    "rom_sha1": runner.rom_sha1, "observation_policy": "O1-NAV v1.3",
                    "text_speed": "from checkpoint" if args.resume else "FAST (newgame fixture)" if args.state == DEFAULT_NEWGAME
                    else "from state",
                    "models": {role: cfg["model"] for role, cfg in models.config["roles"].items()},
                    "max_actions": args.max_actions, "max_calls": models.max_calls, "free_quota_at_start": quota,
                    "config_overrides": args.set, "vision": {role: bool(cfg.get("vision"))
                                                              for role, cfg in models.config["roles"].items()}}
        log = RunLog(args.runs_dir, manifest)
        header = f"{label} | goal: {goal}"
        transcript = TranscriptObserver(log.dir / "transcript.md", header)
        observers = [transcript]
        recorder = None
        if args.record:
            recorder = Recorder(log.dir / "video", header)
            runner.frame_sink = recorder.add_frame
            observers.append(VideoObserver(recorder))
        if args.verbose:
            observers.append(ConsoleObserver())
        def metrics() -> dict:
            return {"run_id": log.run_id, "run": dict(log.counters),
                    "cumulative": dict(Counter(base) + Counter(log.counters))}

        def milestone_checkpoint(tag: str):
            return checkpoint.write(args.checkpoints_dir, f"{log.run_id}-{tag}", runner, state.to_dict(), metrics())

        try:
            summary = run_episode(runner, models, log, args.max_actions, state=state, observers=observers,
                                  on_checkpoint=milestone_checkpoint, counters_before=base)
        except Exception as e:
            log.close("crashed", f"{type(e).__name__}: {e}")
            raise
        finally:
            transcript.close()
            if recorder:
                runner.frame_sink = None
                print("video:", recorder.close())
                if recorder.error:
                    print("recording:", recorder.error)
        # the episode returned between decisions: a safe boundary for the end-of-run checkpoint
        ckpt = checkpoint.write(args.checkpoints_dir, f"{log.run_id}-end", runner, state.to_dict(), metrics())
        cumulative = metrics()["cumulative"]
        benchmark.write(log.dir, manifest | {"run_id": log.run_id}, state, cumulative,
                        end=benchmark.snapshot(state, observe(runner), state.decisions, cumulative))
        print(json.dumps(summary))
        print(log.dir)
        print("checkpoint:", ckpt)
        try:  # the run's report, all sessions so far (evaluation.py)
            print("report:", evaluation.write_report(state.run_name or log.run_id, args.runs_dir, args.reports_dir))
        except (OSError, ValueError, KeyError) as e:
            print("report failed:", e)
    return 0
