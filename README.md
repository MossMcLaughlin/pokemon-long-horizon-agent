# Pokémon Blue: a long-horizon agent benchmark

**Can a small, fast, cheap language model finish a 30-hour game if the harness around it is good enough?**

This repository is an agent harness and an evaluation suite built on Pokémon Blue. One agent plays the real game in
the PyBoy Game Boy emulator, starting from a new game, using button presses only. It gets a single instruction:
*"Play and beat Pokémon Blue."* Code scores its progress against **24 story checkpoints** and records every model
call, token, dollar and second it spent reaching each one.

<p align="center">
  <img src="docs/media/demo.gif" width="800" alt="The agent walks up to Misty, wins the Cerulean Gym battle and receives the CASCADEBADGE; each decision and its reason appear in the panel on the right">
  <br><sub>A recorded run, sped up: the agent beats Misty for the CASCADEBADGE. The right-hand panel shows each decision, the legal options and the model's one-line reason.</sub>
</p>

## Why Pokémon is a good long-horizon benchmark

- **Long horizon.** Finishing the game takes thousands of decisions and tens of thousands of button presses. One
  wrong belief, such as "this house is Oak's lab", can cost hundreds of calls later on.
- **Sparse, ordered progress.** The checkpoints have to happen in order, and the game rarely says what to do next.
- **Partial observability.** The agent sees one screen at a time. It has to build its own map, remember what people
  told it, and notice when its own beliefs are wrong.
- **Many kinds of skill.** Navigation, dialogue, menus, turn-based battles, healing and money, catching and
  training, and recovering after the whole party faints.
- **Cheap and reproducible.** The emulator is deterministic, any moment can be saved and restored, and runs need no GPU.

## What is measured

| | Question | How it's measured |
|---|---|---|
| **Progress** | How far did it get? | The **story ladder**: 24 milestones in the game's usual order, from the starter Pokémon to the Hall of Fame. Code checks each one from player-visible state and game text. A model saying "I beat Brock" counts for nothing. |
| **Effort** | What did it cost? | Model calls (by role), prompt and completion tokens, USD, wall-clock and in-game time, decisions and steps. A snapshot is taken at every milestone, so **calls since the previous milestone** shows where the effort went. |
| **Behaviour** | Why did it go that way? | Invalid replies, fallback answers, stalls and replans, loops caught, and what each action actually did (completed, interrupted, no progress, blocked), plus battles won, lost and fled. |

<details>
<summary>The 24 story milestones</summary>

| # | Milestone | # | Milestone | # | Milestone |
|---|---|---|---|---|---|
| 1 | Starter Pokémon | 9 | Cerulean City | 17 | SOULBADGE |
| 2 | First trainer win | 10 | CASCADEBADGE | 18 | Saffron City |
| 3 | Viridian City | 11 | Vermilion City | 19 | MARSHBADGE |
| 4 | OAK's PARCEL received | 12 | THUNDERBADGE | 20 | Cinnabar Island |
| 5 | OAK's PARCEL delivered | 13 | Lavender Town | 21 | VOLCANOBADGE |
| 6 | POKéDEX | 14 | Celadon City | 22 | EARTHBADGE |
| 7 | Pewter City | 15 | RAINBOWBADGE | 23 | Indigo Plateau |
| 8 | BOULDERBADGE | 16 | Fuchsia City | 24 | Hall of Fame |

</details>

Every session records its code commit (marked if the tree was dirty), the model for each role, config overrides and
its start checkpoint, so every number in a report can be traced to the code and setup that produced it.

## Design principles

1. **Lightweight models, heavy harness.** The aim is to show how far small "flash"-class models get, free ones
   included, when code does the work they are bad at. Code reads the screen, keeps the memory, lists only legal
   actions and carries out multi-step moves. The model makes decisions.
2. **Human-equivalent information.** The agent may read only what a player can see: the screen, its position and
   facing, whether a battle is on, its party, bag and money, and the Town Map name of the place it's in. It never
   gets collision maps, warp destinations, off-screen characters, story flags, enemy hidden stats or RNG. Map ids
   are opaque numbers, and the agent learns for itself what each place is and how places connect
   ([observation policy](docs/TECHNICAL_OVERVIEW.md#32-observation-policy)).
3. **Buttons only, truthful actions.** Gameplay changes the game only through button presses. Every action has a
   frame and press budget and reports what actually happened (moved, turned, bumped, battle started, text
   appeared), not what was intended.
4. **Facts in code, beliefs in the model.** What code can prove (maps walked, exits used, who was talked to,
   every conversation, battle results, the story so far) is kept apart from what the model believes. A model's
   note about a place counts as confirmed only if it quotes text the game actually showed there. Disproved guesses
   are kept on a "ruled out" list so they don't come back.
5. **Models are swappable by config.** Code asks for a *role* (planner, picker), never for a model. Changing a
   model means editing one line in [`config/models.toml`](config/models.toml).

## How it works

```mermaid
flowchart LR
    G["PyBoy + Pokémon Blue"] -->|screen + allowed reads| O["Observe<br/>screen as a text grid, mode,<br/>position, party, bag"]
    O --> M[("Memory, written by code<br/>maps, exits, people, signs,<br/>conversations, battles, goals")]
    M --> T{"Did something<br/>change?"}
    T -->|"yes: new map, battle over,<br/>item, stuck, ..."| P["PLANNER model<br/>check last expectation,<br/>objective, plan, goals"]
    T -->|no| L
    P --> L["Legal options right now<br/>walk to, talk to, explore,<br/>take exit, menu choice, move"]
    L --> C["PICKER model<br/>one option per decision"]
    C --> X["Execute one bounded action<br/>and record what happened"]
    X -->|buttons| G
    X --> M
```

- **Two roles.** The *planner* runs only when something changes. It checks whether its last expectation came
  true, then writes an objective, a short plan, the next move and its own goal list. The *picker* is called once
  per decision and picks from a numbered list of actions that are legal right now. The planner's next move can
  also be carried out directly, without a picker call.
- **Skills turn one call into many steps.** "Go to x, y", "talk to the person at x, y", "explore north" and
  "take the known exit" are multi-step routines made of checked single steps. A wild battle that interrupts a
  walk is fought, and then the walk resumes without a model call.
- **The screen as text.** Gen 1 text, menus and cursors are decoded exactly from the screen's tile buffer, and
  the visible map becomes a labelled grid. The picker can also get the screenshot.
- **Getting unstuck.** A repeat monitor holds back actions that keep failing, "nothing new reached for N
  decisions" triggers a replan, and goals that keep failing are parked until related progress brings them back.
- **Cost control.** A spend guard refuses paid models while the budget is $0. Calls are capped per run and paced
  under rate limits, and fallback models take over on HTTP 429s.
- **Long runs.** A checkpoint saves the emulator and the agent's memory together, so a run can go on for many
  sessions. Each session writes a JSONL event log, a per-decision transcript, an optional 720p video with a
  decision panel, and a report.

## Results

> Results are being finalised and will be published here: the leaderboard of official runs, progress-vs-calls
> curves, and model comparisons on fixed scenarios. Reports are generated from recorded runs with
> `pokemon-agent report --all`.

| Run | Planner / picker | Furthest milestone | Ladder (of 24) | Calls | Tokens | Cost (USD) |
|---|---|---|---|---|---|---|
| _TBD_ | | | | | | |

## Engineering notes

- Python 3.12, with only PyBoy and Pillow as runtime dependencies. Unit tests run without the ROM, and ROM tests
  drive the real game from saved states, including regression scenarios for known failure modes (stairs
  transitions, turning vs moving, multi-page dialogue, YES/NO prompts, naming keyboard, cutscenes).
- Spec first: a written, staged design came before any code; every later change was tied to evidence from a test
  or a recorded run.
- Failures are fixed at their cause, never with extra retries, longer timeouts or more button presses.
- Built with AI-assisted development: designed and directed by the author, implemented with Claude Code under a
  written set of invariants (only the runner touches the emulator, buttons only, reads within the observation
  policy, bounded actions, models swappable by config).

More detail: **[technical overview](docs/TECHNICAL_OVERVIEW.md)** · [evaluation](docs/EVALUATION.md)

## Quick start

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), an [OpenRouter](https://openrouter.ai) API key (free
models work), your own legally obtained Pokémon Blue ROM, and ffmpeg for videos (optional).

```bash
uv sync
cp .env.example .env                                      # then add OPENROUTER_API_KEY
mkdir -p roms && cp /path/to/your/pokemon_blue.gb roms/   # not included; its hash is checked
uv run pokemon-agent setup-newgame                        # creates fixtures/states/newgame.state
uv run pokemon-agent run --run-name RUN001 --max-calls 200 --record
uv run pokemon-agent run --resume checkpoints/<run_id>-end --max-calls 200 --record
uv run pokemon-agent report RUN001                        # reports/RUN001.md
uv run pokemon-agent compare RUN001 RUN002                # side-by-side comparison
uv run pytest -q                                          # unit tests; add -m rom for ROM tests
```

## Repository map

| Path | What |
|---|---|
| `src/pokemon_agent/` | `runner` (the only emulator access) → `rom_profile`, `screen`, `screen_map`, `environment` (observation) → `controller` (one checked action) → `navigation` (skills); `memory`, `state`, `journey`, `goals`, `battles`; `options`, `prompt`, `planner`, `agent` (the loop); `models` (API), `benchmark`, `evaluation`, `checkpoint`, `recording`, `cli` |
| `tests/` | unit tests, and `-m rom` tests on saved game states |
| `scripts/` | `smoke_boot.py`: boots the ROM headless and saves a screenshot (setup check) |
| `config/models.toml` | which model serves each role, budget, rate limits, fallbacks |
| `docs/` | [technical overview](docs/TECHNICAL_OVERVIEW.md), [evaluation](docs/EVALUATION.md), demo media |

## Roadmap

- Scenario benchmarks: fixed checkpoints at known hard spots, each scored on success within a call budget over
  repeated trials, so model and harness changes can be compared cheaply.
- A generic loop detector in place of situation-specific fixes.
- Later-game mechanics: HM moves in the field, dark caves, puzzle floors.
- Model comparisons on the scenario set, including locally served open-weights models.

## License and disclaimer

Code under the [MIT License](LICENSE). This is a research project, not affiliated with or endorsed by Nintendo,
Game Freak, Creatures or The Pokémon Company. No ROM or game assets are included; use your own legally obtained copy.
