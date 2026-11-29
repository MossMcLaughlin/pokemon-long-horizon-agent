# Status

**Last updated:** 2026-11-29 (repo cleaned for publishing; README, MIT license)
**Next task:** T1 below (scenario benchmarks), then T2; RUN011 continues from `checkpoints/20261128-112413-end`.

## Where the project is
- Harness complete through M09 and beyond: button-only runner, observation policy (A2 + A11 + A13), planner + picker
  models by role (`config/models.toml`), skills (walk/talk/explore/exit), memory, goals, battles, catching, healing,
  shops, TM/HM menus, CUT/SURF from the menu, blackout recovery, checkpoints and resume, recording, code-checked
  milestones, reports (`pokemon-agent report/compare`, `docs/EVALUATION.md`). 115 decisions (`docs/DECISIONS.md`),
  every live run in `docs/RUN_LOG.md`. Tests: 219 unit, 85 ROM (`-m rom`).
- **Best run RUN011** (free models, $0; planner and picker `particle-ai/particle-1:free`): 10 of 24 story milestones,
  furthest **CASCADEBADGE** (Misty, #10431), 3,722 calls, 8.85 h wall (`reports/RUN011.md`). Party WARTORTLE L32, the
  other five L3-7. Blackout point: Cerulean Center (map 64). Videos in `runs/2026112*/video/`.
- Other lineages: RUN009 (paid deepseek, $0.52) beat Brock in 1,200 calls (`checkpoints/20261116-231842-end`, Mt. Moon);
  RUN010 (free, nemotron planner) stuck near Pallet (`checkpoints/20261119-125516-end`).
- Constraints: OpenRouter free quota 1,000 calls/day (resets 00:00 UTC; `Models.from_files().free_quota()`), frequent
  429s, free models get withdrawn (ling-3.2-flash went paid-only 2026-11-28).
- Segment command: `caffeinate -i uv run pokemon-agent run --resume <ckpt> --max-actions 5000 --max-calls 200 --record`
  (background), then `uv run python -m pokemon_agent.tools.summarize_run <run_dir>`; log a row in `docs/RUN_LOG.md`.

## Where calls go (RUN011)
| Stretch | Calls | Cost driver |
|---|---|---|
| New game → Pokédex | 190 | efficient |
| Pokédex → Pewter | 1,244 | ~600 lost in Viridian Forest (false wall D-108, phantom item D-107, 429'd models D-106) |
| Pewter → Cerulean | 1,405 | Mt. Moon ~200 calls a crossing; 4 blackouts back through the forest (D-111–D-113) |
| Cerulean → Misty | 646 | 200 lost to a learn-move YES/NO loop (D-114) |
| After Misty (session 19) | 200 | no new ground: circles Cerulean / Routes 4, 24, 25; Cerulean's south exit never tried |

## Next tasks (priority order)
1. **T1 Scenario benchmarks:** fixture checkpoints at known hard spots (Viridian Forest exit, a Mt. Moon crossing, a
   learn-move prompt, "leave Cerulean for new ground", low HP with Centers at different distances), each scored in
   calls by a small runner (20-100 calls), so a fix is checked without a 200-call live segment.
2. **T2 Untried exits:** show the planner exits and map edges never taken in a mostly-seen town (session 19 stall).
3. **T3 General loop detector:** same screen + same choices N times in any mode → a fact for the planner, replacing
   one-off patches (YES/NO loop, "WARTORTLE is already out!" switch loop, back-and-forth walking).
4. **T4 Cave navigation cost:** why GO targets unreachable cells (45 in one Mt. Moon segment); mark them sooner.
5. **T5 Party facts:** state the level spread plainly ("only WARTORTLE is above L7"); training stays the planner's call.
6. **T6 Goal list hygiene:** stale statuses (Brock's goal still "blocked" after the badge), list length.
7. **T7 Next story mechanics:** S.S. Anne / HM01 CUT, Rock Tunnel darkness (dark-screen reads may need owner approval).
8. **T8 Model resilience:** check at run start which configured free models answer; warn before a dead one is used.

## Needs owner
- Review D-106–D-109 and D-111–D-115 (D-103, D-110 approved). Older reviews: D-075, D-096 notes in DECISIONS.
- Optional paid comparison on the T1 scenarios (model vs harness bottleneck): costs money, owner's call.
- Dark-screen reads for Rock Tunnel when T7 gets there.

## Known untested
STRENGTH boulders, Safari Zone, Silph Co. / Rocket Hideout spin and arrow floors, Poké Flute (Snorlax), Card Key doors.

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
