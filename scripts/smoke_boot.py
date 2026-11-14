"""M00a smoke test: boot the ROM headless, tick, save one screenshot.

Throwaway probe. Real emulator access lives in runner.py (M01a).
"""

import sys
from pathlib import Path

from pyboy import PyBoy

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "roms" / "pokemon_blue.gb"
OUT = ROOT / "runs" / "smoke"
FRAMES = 1500  # title screen is up by ~1500 with no input (copyright 300, intro to ~1200)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    pyboy = PyBoy(str(ROM), window="null", sound_emulated=False)
    try:
        pyboy.tick(FRAMES, True)
        path = OUT / f"frame_{FRAMES:04d}.png"
        pyboy.screen.image.save(path)
        print(f"title={pyboy.cartridge_title!r} frames={pyboy.frame_count} screenshot={path}")
    finally:
        pyboy.stop(save=False)  # never write a .ram/.sav next to the ROM
    return 0


if __name__ == "__main__":
    sys.exit(main())
