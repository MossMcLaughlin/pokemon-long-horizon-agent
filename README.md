# Pokémon Blue Agent

An autonomous LLM agent that plays Pokémon Blue in the PyBoy Game Boy emulator using button presses only, guided by a
single goal: **"Play and beat Pokémon Blue."** It gets no scripted route, no story steps and no hidden game data. It
reads the screen and a small, fixed set of player-visible values, plans with a language model, and learns the world
as it goes. The harness is the project; no model is trained or fine-tuned.

**Result so far:** on free models only ($0), the best run (RUN011) left Pallet Town, won the **Boulder Badge** (Brock)
and the **Cascade Badge** (Misty), crossed Viridian Forest and Mt. Moon, and recovered from four blackouts:
10 of 24 story milestones in 3,722 model calls.

| Run | Models | Furthest milestone | Story milestones | Model calls | Cost |
|---|---|---|---|---|---|
| RUN011 | particle-1 (free) | Received the CASCADEBADGE | 10 / 24 | 3,722 | $0.00 |
| RUN009 | deepseek-v4.1-flash (paid) | Received the BOULDERBADGE | 8 / 24 | 1,200 | $0.52 |
| RUN010 | nemotron-3-ultra + ling-3.2-flash (free) | Won a trainer battle | 2 / 24 | 555 | $0.00 |

Full numbers: [`reports/LEADERBOARD.md`](reports/LEADERBOARD.md) and [`reports/RUN011.md`](reports/RUN011.md).

## How it works

```
 emulator (PyBoy)                code (deterministic)                         models (swappable, by config)
 ────────────────                ────────────────────                         ─────────────────────────────
 screen + allowed  ──observe──▶  text grid of the screen, mode, position,
 player-visible RAM              party/bag; memory of maps, exits, people,
                                 signs, battles, goals, story so far
                                         │
                                         ├── on events only ─────────────▶  PLANNER: situation, objective,
                                         │   (battle ended, new map,         plan, expected result, goal list
                                         │    stuck, item received, ...)
                                         ▼
                                 legal options right now  ───────────────▶  PICKER: one option, or GO x y /
                                 (walk to, talk to, explore, exit,           TALK x y (sees the screenshot)
                                  menu choice, move, item, ...)
                                         │
 buttons  ◀──── one bounded action ──────┘   ...then records what actually happened (steps, pages, map change)
```

- **Buttons only.** `runner.py` is the only module that touches the emulator. Gameplay changes the game only by
  pressing buttons; every action has a frame/press budget and reports what really happened (moved, bumped, battle
  started, text appeared), never what was intended.
- **Human-equivalent information.** The agent may read only what a player can see: the screen, its own position and
  facing, whether a battle is on, its party, bag and money. It is never given collision maps, warp destinations,
  off-screen NPCs, story flags, enemy hidden data or RNG ([observation policy](docs/DESIGN_AMENDMENTS.md)). Map
  numbers are opaque ids; it learns what and where each place is.
- **Planner + picker.** A planner model is called only when something changes and keeps the chain of thought
  (objective, plan, its own goal list). A cheaper picker chooses one legal option per decision. Multi-step skills
  (walk to a cell, talk to someone, explore a direction) turn one call into many steps.
- **Memory written by code.** Maps seen, exits taken, walls bumped, people and signs, conversations, battle records,
  the story so far and the last Pokémon Center that healed the party. Distances are counted in map changes the agent
  has actually made.
- **Cost control.** Model roles are set in [`config/models.toml`](config/models.toml) and swapped by config only. A
  spend guard refuses any non-free model while the budget is 0; calls are capped per run and paced under rate limits,
  with fallback models on HTTP 429s.
- **Reproducible runs.** Checkpoints (emulator + agent memory) let long runs continue across sessions; every run
  writes a JSONL event log, an optional video with a decision panel, and a report of milestones checked by code.

## Engineering notes

- About 7,000 lines of Python (stdlib + PyBoy + Pillow), 219 unit tests and 85 tests that drive the real ROM.
- Every design change is recorded with its evidence in [`docs/DECISIONS.md`](docs/DECISIONS.md) (115 decisions),
  and every live run in [`docs/RUN_LOG.md`](docs/RUN_LOG.md).
- Failures are fixed at their cause, not with more retries or bigger timeouts. Examples from the logs:
  - A blackout on foot was saved as a map exit (Mt. Moon → Viridian City); map changes with a fainted party no
    longer count as exits (D-113).
  - The picker answered NO to "Delete a move?" and NO to "Abandon learning?" 70 times; its own answers now show in
    the conversation it reads, with a notice when lines repeat (D-114).
  - The planner kept walking past nearby Pokémon Centers to the one named in its own goal; the prompt now compares
    the two, as a fact (D-113).

## Quick start

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), an [OpenRouter](https://openrouter.ai) API key (free
models work), your own legally obtained Pokémon Blue ROM, and ffmpeg for videos (optional).

```bash
uv sync
cp .env.example .env                        # then add OPENROUTER_API_KEY
mkdir -p roms && cp /path/to/your/pokemon_blue.gb roms/   # not included; its SHA is checked
uv run pokemon-agent setup-newgame          # creates fixtures/states/newgame.state
uv run pokemon-agent run --run-name RUN012 --max-calls 200 --record
uv run pokemon-agent run --resume checkpoints/<run_id>-end --max-calls 200 --record
uv run pokemon-agent report RUN012          # reports/RUN012.md
uv run pytest -q                            # unit tests; add -m rom for the ROM tests
```

## Repository map

| Path | What |
|---|---|
| `src/pokemon_agent/` | `runner` (only emulator access) → `rom_profile`, `screen`, `screen_map`, `environment` (observation) → `controller` (one checked action) → `navigation` (skills); `memory`, `state`, `journey`, `goals`, `battles`; `options`, `prompt`, `planner`, `agent` (the loop); `models` (API), `benchmark`, `evaluation`, `checkpoint`, `recording`, `cli` |
| `tests/` | unit tests and `-m rom` tests on saved game states |
| `config/models.toml` | which model serves each role, budget and rate limits |
| `docs/` | [status and next steps](docs/STATUS.md), [decisions](docs/DECISIONS.md), [run log](docs/RUN_LOG.md), [evaluation](docs/EVALUATION.md), [models](docs/MODELS.md), [spec digest](docs/SPEC_DIGEST.md), original design in `docs/design/` |
| `reports/` | per-run reports, comparisons and the leaderboard |

## Next steps

Repeatable scenario benchmarks at known hard spots (forest, cave, menus) to test each change cheaply; showing the
planner exits it has never taken; a general loop detector; lower navigation cost in caves; then the next story
mechanics (S.S. Anne, Cut, Rock Tunnel). Details in [`docs/STATUS.md`](docs/STATUS.md).

## Built with

Designed and directed by Moss McLaughlin; implemented with Claude Code working from the written spec in `docs/design/`
under the rules in [`CLAUDE.md`](CLAUDE.md).

## License and disclaimer

Code under the [MIT License](LICENSE). This is a research project, not affiliated with or endorsed by Nintendo, Game
Freak, Creatures or The Pokémon Company. No ROM or game assets are included; use your own legally obtained copy.
