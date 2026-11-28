# Status

**Current milestone:** M09 passed 2026-11-16 (RUN009 beat Brock); review + eval suite done 2026-11-19; M10 to be scoped
**Next task:** continue RUN011 from `checkpoints/20261128-112413-end` (Cerulean/Route 4, CASCADEBADGE, WARTORTLE L31+, blackout point Cerulean Center); gap first: after Misty it circles Cerulean/Routes 4, 24, 25 and never tries the city's south side (see below)
**Last updated:** 2026-11-28 (RUN011 sessions 15-19, 998 free calls; D-113–D-115)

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

## Next task: a long free-model run (RUN011 onward) toward Pewter and beyond; then M10 scoping with the reports
**RUN011 sessions 2-6 (2026-11-20, 995 free calls, $0, `reports/RUN011.md`):** now 1,395 calls, 6 ladder milestones (no new one: Pewter not reached), plus first catch and party of 6; WARTORTLE L16 + PIDGEY, 2 METAPOD, 2 CATERPIE; 58 battles won, 1 blackout (recovered at the Center). Stuck in Viridian Forest for ~600 calls: a false wall (D-108), a phantom item ball (D-107), weak picks while the better free models 429'd (D-106). End: `checkpoints/20261120-213252-end`, in the forest, memory routes to the north strip.
**RUN011 sessions 7-11 (2026-11-21, 929 free calls, $0):** now 2,324 calls; **Reached PEWTER CITY** (#3656) and **BOULDERBADGE** (#4066, 1,674 calls), WARTORTLE L20, 125 battles won, 3 blackouts. D-109 resumed 17 battle-cut walks (the forest exit at last); D-110 (owner-approved) names "POKé"/"MART" doors. End: `checkpoints/20261121-191347-end`, Mt. Moon.
**RUN011 sessions 12-14 (2026-11-22, 600 free calls, $0):** Mt. Moon: 7 trainers incl. 2 ROCKETs, TM01, HELIX FOSSIL; 4th blackout right after the fossil (woke in Viridian, walked all the way back). D-111 (blackout point shown), D-112 (FAINTED, Center doors nearest first).
**RUN011 sessions 15-19 (2026-11-28, 998 free calls, $0):** crossed Mt. Moon, **Reached CERULEAN CITY** (#8623) and healed there (blackout point moved), Nugget Bridge + Route 25, Bill's SEA COTTAGE, **CASCADEBADGE** (MISTY #10431), TM11; 11 of 24 ladder milestones. Picker model now particle-1 (ling-3.2-flash :free went paid-only, HTTP 404). Session 17 lost 200 calls to the WITHDRAW learn-move questions going round (NO/NO) → D-114, which ended it at once in session 18.
**Next gap (2026-11-28):** session 19 found no new ground: it went between Cerulean, Route 4, 24 and 25 and ended with a goal to go back west to Route 3; Cerulean's south exit was never tried. Look at what the planner sees about unexplored map edges/exits in a town it has mostly seen.
**Earlier gap (closed by D-113 / session 15 healing in Cerulean):** the planner still heads for the Viridian Center (its own goal text "Heal the party at the Viridian City Pokémon Center" persists across plans) and has never used the Pewter or Route 4 Center, so every blackout costs the forest again. Candidates: a planner trigger when the party needs care and a seen Center is nearer than the last one used; or a goal tidy rule dropping a place-named heal goal when a nearer Center is known. Also: Mt. Moon's maze costs ~200 calls a crossing (45 GOs to unreachable cells in session 12).
**Best lineage now: RUN011** (new game 2026-11-19, all free: planner particle-1, picker ling-3.2-flash; `checkpoints/20261119-133749-end`, Viridian/Route 1, SQUIRTLE L8, Pokédex in the bag, no balls): 6 story milestones in 400 calls, POKéDEX at 190 calls (RUN009 paid 240). Report `reports/RUN011.md`; RUN010 vs RUN011 in `reports/compare-RUN010-vs-RUN011.md`.
**2026-11-19 review and improvements (D-094–D-101):** planner's NEXT carried out without a picker call (D-094, ~25% of calls); TM/HM party screen decoded (D-095; learn-move, HM teach/use, CUT checked with fixtures); evaluation suite (D-096, `docs/EVALUATION.md`: `pokemon-agent report / compare`, auto report after every run, leaderboard); walked x/y range per map (D-097); picker sees newest 3 ruled-out guesses (D-098); flee page not a conversation (D-099); planner model particle-1 after a probe and an A/B (D-100); no exit straight back for 3 decisions after arriving (D-101). D-092 goal parking confirmed live.
**Picker A/B (D-102):** from RUN011's end, both arms (ling / particle-1 pickers, 120 calls each) bought POKé BALLs, caught on their own and reached Viridian Forest; no switch. Their checkpoints (`checkpoints/20261119-143255-end`: SQUIRTLE L9, PIDGEY, RATTATA, Viridian Forest) are main-goal continuations of RUN011 and could be adopted as RUN011 session 2 (owner's call).
**Other lineages:** RUN009 (paid deepseek) beat Brock, in Mt. Moon (`checkpoints/20261116-231842-end`; free tests from there: TEST-FREE3/3b). RUN010 (free, nemotron planner) stuck near Pallet (`checkpoints/20261119-125516-end`).
Owner review items: `Pokémon Agent — Decisions for Owner Review` (Claude Docs, https://claude.ai/artifact/4884mVUg4AGq8NUbQdRCnw); new since then: see the queue below.

**Gaps closed 2026-11-19 late:** water `~`, small trees `T`, ledges `v < >` and impassable tile pairs (Mt. Moon's raised floors) decoded from ROM tables; routes jump ledges one way, cross water while surfing, avoid the walls; "face the water/tree" option + SURF/CUT from the party menu checked on the ROM (D-103, `tests/test_terrain_rom.py`); 429'd models cool down 30 s, particle-1 is the picker's first fallback (D-104); a parked goal returns only on related progress (D-105).
**Known gaps:** blackout recovery only seen once (RUN009, worked); STRENGTH boulders, Safari Zone, the Silph Co. / Rocket Hideout spin and arrow floors, the Poké Flute (Snorlax) and the Card Key doors are untested.

## Owner review queue (review at milestone end; details in docs/DECISIONS.md)
**New 2026-11-20:** D-106 8 s rate-limit cooldown + hollow-cursor menus; D-107 refused plan moves ruled out, planner retries particle-1 4 times on 429 (config `retries_429`); D-108 first-step bumps after battles not walls, bump-marked moves as a last-resort route.
**New 2026-11-21:** D-109 a walk a wild battle cut short is carried on without a model call; D-110 "POKé"/"MART" painted by doors name them (owner-approved); D-111 the blackout return point (last Center that healed) is shown; D-112 FAINTED shown, Center doors nearest first.
**New 2026-11-28:** D-114 answers in the conversation record + "going round" notice; D-115 badge matcher wider; picker model particle-1 (config). D-113 a heal goal naming a farther Center is compared with the nearest known one; a blackout on foot no longer saves a false exit (and checkpoints drop one).
**New 2026-11-19 late:** D-103 approved by the owner 2026-11-20; D-104 picker fallback order (config) and 429 cooldown; D-105 parked-goal rule.
**New 2026-11-19:** D-100 planner model switched to particle-ai/particle-1:free (config); D-094 planner moves without a picker call; D-101 no exit straight back; D-096 report/leaderboard format (for publishing). 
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
