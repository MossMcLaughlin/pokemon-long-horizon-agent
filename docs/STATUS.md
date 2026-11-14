# Status

**Current milestone:** M01 Runner
**Next task:** M01c
**Last updated:** 2026-11-14 (M01b done)

## Done
- M00a Environment probe + project skeleton (commit after 464013e). Smoke: `uv run python scripts/smoke_boot.py` → `runs/smoke/frame_1500.png` (title screen).

- M01a Runner (`src/pokemon_agent/runner.py`): `Runner.open/close`, `press`, `wait`, `capture`, `read_bytes`, step/epoch counters. R01 passes (`-m rom`). Only `runner.py` imports pyboy.

- M01b Save/load: `Runner.save_state/load_state`, epoch bump on load, stale-epoch rejection. R02 passes (`-m rom`).

## Next task: M01c `setup_newgame` fixture + watch/manual
Goal: INSTRUMENTED-FIXTURE script that presses through title/intro (preset names), sets text FAST + animations OFF, saves `fixtures/states/newgame.state` at the first controllable frame (A10); `--watch` window mode; manual play command from a state.

## Then (planned tasks, adjust freely)
- M02a ROM profile verification (`docs/ROM_PROFILE.md`) and nav/mode/facing readers.
- M02b Tile-buffer text/menu/cursor decoder.
- M03a `step` (R03–R05) · M03b `advance_one_page` (R06, R09) · M03c choice/naming (R07, R08).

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
| Boot timing (no input) | copyright ~300 frames, Game Freak intro to ~1200, title screen by 1500 | `scripts/smoke_boot.py` + 300-frame contact sheet |

## Open issues
- None yet.
