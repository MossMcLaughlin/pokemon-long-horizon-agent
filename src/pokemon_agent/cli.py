"""Command line entry point: `pokemon-agent --help`."""

from __future__ import annotations

import argparse
import json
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
    run.add_argument("--label", default="AUTONOMOUS-NEW")
    run.add_argument("--models", type=Path, default=Path("config/models.toml"))
    run.add_argument("--runs-dir", type=Path, default=Path("runs"))
    run.add_argument("--watch", action="store_true", help="show a real-time window")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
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
        from pokemon_agent.agent import GOAL, run_episode
        from pokemon_agent.models import Models
        from pokemon_agent.runlog import RunLog

        models = Models.from_files(args.models)
        with Runner.open(args.rom, watch=args.watch) as runner:
            runner.load_state(args.state)
            manifest = {"label": args.label, "goal": GOAL, "start_state": str(args.state),
                        "rom_sha1": runner.rom_sha1, "observation_policy": "O1-NAV v1.3",
                        "text_speed": "FAST (newgame fixture)" if args.state == DEFAULT_NEWGAME else "from state",
                        "models": {role: cfg["model"] for role, cfg in models.config["roles"].items()},
                        "max_actions": args.max_actions}
            log = RunLog(args.runs_dir, manifest)
            print(json.dumps(run_episode(runner, models, log, args.max_actions)))
            print(log.dir)
    return 0
