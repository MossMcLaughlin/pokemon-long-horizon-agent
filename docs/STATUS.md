# Status

**Current milestone:** M06 broad goal (M05 complete)
**Next task:** M07 (rest) — M06 GATE-STARTER passed 2026-11-15
**Last updated:** 2026-11-14 (decision-quality work, A11, M07 battle screens)

## Done
- M00a Environment probe + project skeleton (commit after 464013e). Smoke: `uv run python scripts/smoke_boot.py` → `runs/smoke/frame_1500.png` (title screen).

- M01a Runner (`src/pokemon_agent/runner.py`): `Runner.open/close`, `press`, `wait`, `capture`, `read_bytes`, step/epoch counters. R01 passes (`-m rom`). Only `runner.py` imports pyboy.

- M01b Save/load: `Runner.save_state/load_state`, epoch bump on load, stale-epoch rejection. R02 passes (`-m rom`).

- M01c `pokemon-agent setup-newgame` → `fixtures/states/newgame.state` (BLUE/RED, text FAST, anim OFF, bedroom, deterministic); `--watch` window; `pokemon-agent play --state S [--save-to N]` (manual, not auto-tested: needs a human to close the window).

- M02a `rom_profile.py` (SHA-gated A2 readers: nav, facing, in_battle, tile map); all nav rows verified on ROM (see `docs/ROM_PROFILE.md`).

- M02b `screen.py`: tile buffer → boxes, lines, ▶/▷/▼, options/selected, free text; `classify_mode` (overworld/dialogue/choice/menu/naming/battle/transition/unknown). Verified on real intro/bedroom/start-menu/stairs screens.

- M03a `environment.observe` + `controller.step` (R03 turn_only, R04 no_progress/not permanent, R05 stairs scene_transition) pass on ROM.

- M03b `controller.advance_one_page` — R06 Mom (7 lines in order, one A per call) and R09 Oak cutscene (Pallet → lab, 25+ pages, no deadlock) pass on ROM.

- M03c `controller.select_visible_option`; R07 (YES/NO: helper stops, NO/YES confirmed only with verified ▶) and R08 (nickname keyboard = `naming`, helpers rejected) pass. Dex page decoded. **M03 milestone complete: R01–R09 all pass.**

- M04a `models.py` (free-only guard, pacing, 429 backoff, per-role max_tokens), `runlog.py`, `tools/summarize_run.py`, `agent.py` skeleton, `pokemon-agent run`. Live smoke: choose + plan answered on free nemotron models, $0 reported.

- M04b `memory.py` (A5 spatial memory) + `navigation.py` (navigate_to / explore / take_warp); agent offers skills so one model call drives many steps. Bedroom exploration finds the stairs on the ROM.

- M05 GATE-NAV-SMOKE passed on attempt 5 (`runs/20261114-195720`, video 7.5 MB): live free model left the house and entered another building (map 39), 45 calls, $0. Attempts 1–4 and their fixes (D-016…D-019) in `docs/RUN_LOG.md`. Recorder deletes frames after a successful encode.

- M06a checkpoints (`checkpoint.py`, D-020): emulator + agent.json + runtime + metrics, manifest last, never overwrite; every run ends with `checkpoints/<run_id>-end`; `run --resume <ckpt>` continues (AUTONOMOUS-CHECKPOINT, cumulative counters). R12 passes on ROM; CLI resume verified live ($0, 3 calls).

- M06b milestones (D-021): model may add `MILESTONE: …`; coordinator dedupes, verifies with the party count (A2) → `confirmed`/`pending_review`, writes `milestones.jsonl` and a milestone checkpoint. ROM test: claim at Oak's question = pending, at the nickname prompt = confirmed (party 0 → 1), checkpoint restores with party 1.

- Decision quality (owner-requested, after M05): planner role, memory in prompts, GO x y with grid screenshot, conversations remembered, explore on the screen map (D-022…D-029). M05 task now reaches another building in 16–21 decisions (was 43).
- A11 (owner-approved): on-screen walkability, door positions, people (sprites) → `screen_map.py`, cross-checked against PyBoy collision.
- M07 started: own-party reader + move names (ROM text), battle text as dialogue, 2-column battle menu, move list, enemy HP bar %; ROM test drives the real rival battle turn.

- **M06c GATE-STARTER passed (2026-11-15)**: main goal only, own play — Oak triggered at the town's north edge, fire Pokémon chosen, no nickname (`runs/20261114-235206`, decision 95); claim confirmed (party 0→1) with milestone checkpoint `checkpoints/20261115-000213-m02`. Then **won the rival battle** live (`runs/20261115-000213`).
- M07 so far: party reader, battle text/menus/move list, enemy HP bar, level-up page (D-028, D-031); **R11 passes** (wild battle interrupts go_to on Route 1, RUN, route resumes).

## Next task: M07 rest → M08
- Perception pass (A13, D-033, D-034): Town Map location names + nearby places (planner), people's appearance, `talk` skill, replan on resume. Plus D-035: remembered screens (routes + planner sketch), plan-progress feedback, GO-to-wall refusal, agent.py split. Untested live.
- Quality brief (`claude/AGENT_QUALITY_TASKS.md`) done 2026-11-15: D-042 two views, D-043 readable plans + event triggers, D-044 evidence / ruled out / game notes / story. Rotation A (`runs/20261115-192856`) got the starter at #71 with no rival's-house loop; D-045 cut conversation replans and turns GO onto a person/sign into TALK. Rotation done (A, A2, B, C, D; table in docs/MODELS.md): ling-flash (with or without screenshot) and super-vl all get a starter by #71–80 with no rival's-house loop; particle-1 does not. Picker stays ling-flash + screenshot.
- Live, after the free quota resets at 00:00 UTC (19:00 EST; 995/1000 used on 2026-11-15 UTC): first a new game (`uv run pokemon-agent run --max-actions 120 --record --verbose`) to compare perception with run 4, then `--resume checkpoints/20261115-080850-end` toward Viridian (Oak's parcel).
- Done in D-046 (repeat counts cleared on a new conversation): **owner note, run `20261115-192856`:** the agent planned Squirtle (middle ball, x 7 y 3) but got CHARMANDER. Cause: it picked the middle ball at #56 and #59, but each time the rival/Oak cutscene talked instead of the ball, and the repeat limit (`options.REPEAT_LIMIT`, picks per spot in `agent.run_episode`) then withheld the middle ball at #62. The picker read its absence as "the middle ball is done" and took the left one. Fix idea: don't count a pick toward the repeat limit when it opened someone else's conversation (or reset the counts when new text appears), and say why an option is withheld instead of silently dropping it.
- Done in D-046 (settle before planning; quoted notes): **rotation runs:** (1) conversation replans still take 12–13 of 16–18 planner calls per run (D-045's 3-decision wait barely helps, since walking to a sign and reading it takes 3+ decisions); idea: one plan per conversation burst, i.e. wait until the overworld has had no new text for a few decisions, or let a conversation replan only if it named a person/place not seen before. (2) LEARNED notes can be wrong guesses that then persist ("middle ball contains Bulbasaur", "the balls do not select the starter"); idea: a note must quote recorded text or an event, like the brief's NOTE-with-quote, otherwise it is shown as a guess.
- M08: catch, heal at a Center, nested interruptions. M09 Brock.

## Owner review queue (review at milestone end; details in docs/DECISIONS.md)
Owner asked (2026-11-14) that tasks chain automatically when nothing needs approval. Decisions worth a look:
- D-004/D-005 Runner limits; `epoch=` optional until M03 controller makes it mandatory.
- D-006 fixture input gating (text, then still screen) — same input-readiness gap will matter in M03.
- D-008 closed by D-010: `observe` marks nav `transitional` on blank frames.
- D-018 progress monitor, option notes, screenshot + one-sentence reason per decision (attempt 3 lesson).
- D-022…D-029 decision quality, planner, GO, screen map (A11), explore, battles, novelty notes — see DECISIONS.md and docs/MODELS.md.
- D-021 milestone claims (prompt line), party-count verification, milestone checkpoints.
- D-020 checkpoint bundle, end-of-run checkpoints, `run --resume`, cumulative counters.
- D-019 recording survives a full disk; monitor counts exits per map; exit notes show start map and entry count (attempt 4 lesson).
- D-015/16/17 recording + quota cap; `choose` reasoning off; explore slides along walls. Live runs in docs/RUN_LOG.md.
- D-014 spatial memory + skills; BFS avoids an edge after 2 failures, a success clears it.
- D-013 urllib+certifi adapter; nemotron free models (gemma :free 429'd); agent skeleton calls the model per action until M04b.
- D-012 menu settle gate (no visible readiness cue for menus; 4 stable frames = 2× measured); dex-page decoding.
- D-011 dialogue readiness = ▼ drawn on screen (tile buffer runs ahead); no-▼ final pages after 80 f stable.
- D-010 step calibration; `input_ignored` after warps (game ignores input ~24 f, no visible cue).
- D-009 decoder mode precedence; YES/NO + battle menus verified only synthetically so far.

## Then (planned tasks, adjust freely; order from A6)
- M06 broad goal + starter + checkpoints (R10–R12) · M07 battle/NPC/resource readers · M08 capture/heal · M09 Brock.

## Verified facts
| Item | Value | How verified |
|---|---|---|
| Mac / arch | macOS 26.5.2 (25F84), arm64 | `sw_vers`, `uname -m` |
| Python / uv | Python 3.12.0 (project pinned 3.12), uv 0.12.19, git 2.50.1 | `--version` |
| PyBoy version | 2.9.0 (latest resolved), + Pillow 13.0.0 for screenshots, pytest 9.2.0 | `uv add`, `importlib.metadata` |
| ROM file / SHA-1 | `roms/pokemon_blue.gb`, 1 MiB, SHA-1 `d7037c83e1ae5b39bde3c30787637ba1d4c48ce2` (matches expected), SHA-256 `2a951313c2640e8c2cb21f25d1db019ae6245d9c7121f754fa61afd7bee6452d` | `shasum` |
| ROM header title | `POKEMON BLUE`, version 0x00, cart type 0x13 (MBC3+RAM+battery) | bytes 0x134–0x143, 0x14C, 0x147 |
| Joypad latch (test-only read) | hJoyInput `0xFFF8`: A=1 B=2 Sel=4 Start=8 R=16 L=32 U=64 D=128; set 1 tick after press, cleared 1 tick after release | `tests/test_runner_rom.py` |
| PyBoy state contents | `load_state` restores RAM and screen buffer immediately (no tick); `frame_count` is NOT restored (monotonic session counter) | `test_r02_*` |
| Menu input readiness | press sent when menu text first appears in wTileMap is ignored; accepted 4 frames later (screen still) | `setup_newgame` probe |
| New game (fixture) | bedroom settled at 3620 frames after boot; start pos y=6 x=3 facing up(4); 2-frame tap turns, 16-frame hold moves 1 tile | `test_setup_newgame_rom.py` |
| wCurMap at title | already reads 0x26 before NEW GAME, so map id alone is not proof of being in-game | probe |
| Warp timing (stairs) | wCurMap/x/y change ~24 frames before the fade starts; old room still on screen meanwhile | `test_screen_rom.py` probe |
| Movement timing | joypad read every 2nd frame; 2-frame tap: turn-only from other facing, exactly 1 tile from same facing; walk = 16 f/tile, coords update at end; input ignored ~24 f after warp arrival | `test_controller_rom.py`, D-010 |
| Dialogue timing (FAST) | 1 char/frame; ▼ blinks ~40 on/38 off; A on the frame ▼ enters wTileMap is missed; final pages often have no ▼ but wait for A | `test_dialogue_rom.py`, D-011 |
| Menu timing | YES/NO accepts input 1–2 frames after ▶ appears (no visible cue); dex page uses border tiles 0x63–0x6F | `test_choice_rom.py`, D-012 |
| Free models (2026-11-14) | 14 `:free` on OpenRouter; gemma-4 :free → 429 upstream; nemotron-3.5-super-vl ~1.5–7 s, 70–300 reasoning tokens, cost 0.0 reported | smoke calls, D-013 |
| Boot timing (no input) | copyright ~300 frames, Game Freak intro to ~1200, title screen by 1500 | `scripts/smoke_boot.py` + 300-frame contact sheet |

## Open issues
- None yet.
