# Status

**Current milestone:** M09 passed 2026-11-16 (RUN009 beat Brock); M10 to be scoped
**Next task:** M10 later game (scope it): RUN009 beat Brock (#2016) and is in Mt. Moon (`checkpoints/20261116-231842-end`, WARTORTLE L19, 1200 calls, $0.52); D-084 planned GO routes work live
**Last updated:** 2026-11-18 (free-credit test day: D-085–D-093, A14; TEST-FREE1–3b and RUN010 in docs/RUN_LOG.md)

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

## Next task: M10 later game (scope it)
**Main lineage:** RUN009 beat Brock and is in Mt. Moon (`checkpoints/20261116-231842-end`, WARTORTLE L19). Free-model test sessions from there: TEST-FREE3 (hung in explore, fixed by D-090/D-091) and TEST-FREE3b (`checkpoints/20261118-141730-end`, Mt. Moon, no POKé BALLs left).
**2026-11-18 free-credit tests (TEST-FREE1–3b, $0):** all four owner-requested behaviours seen live in TEST-FREE2 (directed goal from RUN007's Pewter checkpoint): bought 3 POKé BALLs, caught a new RATTATA, nicknamed it RATTY, won a battle with both Pokémon after a switch. New since RUN009: bounded planner view (D-085), catch/switch/nickname/amount options (D-086), tall grass on the screen grid + directed test goals from checkpoints (D-087), battle levels + nickname in battle (D-088), STOP file (D-089), explore around known bumps (D-090), per-action frame budget + recording in parts with a disk floor (D-091).
**RUN010** (new game, all free, 400 calls, `checkpoints/20261118-163249-end`): starter #133, rival won, wild win, then stuck between Pallet and Route 1 on a wrong goal (fixed by D-092 goal parking, D-093 signs); fixes not yet tried live (free quota used up: 995/1000). Next free day: resume RUN010 from its end checkpoint and check that the parked goal frees it to reach Viridian.
**Seen on the main goal:** the free planner never plans to buy balls or catch (TEST-FREE1); the picker used the catch option on its own once (TEST-FREE3, CLEFAIRY broke free).
Owner review items: `Pokémon Agent — Decisions for Owner Review` (Claude Docs, https://claude.ai/artifact/4884mVUg4AGq8NUbQdRCnw); new since then: A14, D-087 grass, directed-goal resume.
Earlier lineages: RUN008 (Viridian, parcel), RUN007 ended at Pewter City (`checkpoints/20261116-145242-end`, CHARMANDER L14).

**Known gaps to look at later:** party screen when choosing a Pokémon for an item outside battle (decoded, only checked in battle and in R15); the "learn a new move / delete a move?" sequence; evolution screens; blackout recovery (the game warps to the last Center; the story line is written, nothing else); the planner view is bounded (D-085: maps 8.9k -> 5.8k on RUN009) but the picker's maps section can still reach ~4k characters; Mt. Moon's raised floors look walkable on the screen grid (only bumping shows them, D-090).

## Owner review queue (review at milestone end; details in docs/DECISIONS.md)
**New 2026-11-18:** A14 Pokédex caught marks (owner-requested); D-087 tall grass decoded from the ROM tileset header (new derived information: please confirm); D-087 directed `--goal` on resume replaces goals (TARGETED-AUTONOMY-TEST only); D-091 action frame budget (18,000) and 1 GB recording floor.
**Reviewed 2026-11-16 (D-075):** D-067–D-074, A13 labels, fixture, D-027 approved; D-072 approved for now (watch for mislabelled buildings later); model-claimed milestones (D-021) removed.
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
