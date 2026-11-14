# Status

**Current milestone:** M01 Runner
**Next task:** M01a
**Last updated:** 2026-11-14 (M00a done)

## Done
- M00a Environment probe + project skeleton (commit after 464013e). Smoke: `uv run python scripts/smoke_boot.py` → `runs/smoke/frame_1500.png` (title screen).

## Next task: M01a Runner
Goal: `src/pokemon_agent/runner.py`, the only PyBoy-touching module: open/close (headless, `stop(save=False)`), `press(button, hold, release)`, `wait(frames)`, frame copy, step/epoch counter. ROM-free unit tests where possible; ROM tests marked `rom`.

## Then (planned tasks, adjust freely)
- M01b Save/load state, epoch bump, stale-action rejection (R01, R02).
- M01c `setup_newgame` fixture (A10) + `--watch` window + manual play command.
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
| Boot timing (no input) | copyright ~300 frames, Game Freak intro to ~1200, title screen by 1500 | `scripts/smoke_boot.py` + 300-frame contact sheet |

## Open issues
- None yet.
