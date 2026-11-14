"""M00a smoke test: boot the ROM headless through the Runner, save one screenshot."""

import sys
from pathlib import Path

from PIL import Image

from pokemon_agent.runner import Runner

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "roms" / "pokemon_blue.gb"
OUT = ROOT / "runs" / "smoke"
FRAMES = 1500  # title screen is up by ~1500 with no input (copyright 300, intro to ~1200)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with Runner.open(ROM) as runner:
        res = runner.wait(FRAMES)
        cap = runner.capture()
    path = OUT / f"frame_{cap.frame_count:04d}.png"
    Image.fromarray(cap.frame).save(path)
    print(f"frames={res.frames} stopped={res.stopped} screenshot={path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
