# Pokémon Blue Agent

An autonomous agent that plays Pokémon Blue in PyBoy using Game Boy buttons only. The harness is the project; no model training. First goal: Brock. Stretch: Champion.

## Read at session start (and nothing else unless needed)
1. `docs/STATUS.md`: current task, next step, verified facts.
2. `docs/SPEC_DIGEST.md` + `docs/DESIGN_AMENDMENTS.md`: the design (amendments win over digest).
3. `docs/design/`: original full spec. Open a specific section only when the digest is not enough.

## Invariants (never break)
- `runner.py` is the only code that touches PyBoy: presses, ticks, reads, saves. Everything else goes through it.
- Gameplay changes the game only through button presses. No RAM writes, no wrapper setters, except in clearly labelled test fixtures.
- The agent may read only what `docs/DESIGN_AMENDMENTS.md` §Observation policy (A2 + A11 + A13) allows. Never warp destinations, off-screen collision/NPCs, flags, enemy hidden data, RNG.
- Every action is bounded (frame/press budgets) and returns what actually happened. Unknown stays unknown. Never fix timing bugs by adding A presses or bigger timeouts; find the cause.
- Main runs get one goal: "Play and beat Pokémon Blue". No hard-coded routes or story steps.
- Models are swappable by config only (`config/models.toml`). No model-specific code outside `models.py`.

## Working rules
- Owner gives broad autonomy. Make engineering decisions yourself, then report them in the task report.
- Stop and ask BEFORE: widening what the agent may read; anything that costs money (paid model calls, purchases); anything destructive (deleting user files, rewriting git history, touching `roms/`); adding a heavy dependency or framework.
- One task per session. Keep tasks small. Finish with `/task-report`.
- Commit locally after each passing task (`git add -A && git commit`). Never push.
- Never read `.env`. Code loads secrets at runtime.
- Prefer stdlib and small functions. Do not create files or abstractions before they are needed.

## Token habits
- Run tests quietly: `uv run pytest -q`. Show only failures.
- Read run results via `uv run python -m pokemon_agent.tools.summarize_run <run_dir>` (once it exists), not raw `events.jsonl`.
- Look at screenshots only when diagnosing a failure.
- Do not spawn subagents.

## Commands
- Install/sync: `uv sync`
- Tests (no ROM): `uv run pytest -q`
- Tests (with ROM): `uv run pytest -q -m rom`
- CLI: `uv run pokemon-agent --help` (created in M01)

## Layout (grows as needed)
`src/pokemon_agent/` code · `tests/` · `config/` · `docs/` · `roms/` (ignored) · `runs/`, `checkpoints/`, `fixtures/states/` (ignored)
Code, one job per module: `runner` (only PyBoy toucher) → `rom_profile` (allowed reads) → `screen`, `screen_map`, `environment` (observation) → `controller` (one checked action) → `navigation` (multi-step skills) · `memory` (spatial facts) · `state` (what the agent carries) · `options` (legal actions, parse, execute) · `prompt` (what models read) · `planner` · `goals` (to-do list) · `journey` (where it has been) · `benchmark` (official run statistics) · `battles` (battle records) · `milestones` · `agent` (the loop) · `models` (API) · `runlog`, `recording`, `checkpoint`, `cli`.
