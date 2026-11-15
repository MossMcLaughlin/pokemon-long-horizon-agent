"""Screenshot for the model: the frame enlarged, with a coordinate grid in the margins.

The player always stands on the same screen cell: the 16×16 block whose top-left pixel is
(64, 64). So every visible block maps to map coordinates from the player's own (x, y), an
allowed read (A2). No tile or collision data is used: the grid only labels where things are,
so the model can name a cell it sees ("GO 3 7"). Marks come from the agent's own memory
(exits it has walked through, where it arrived).
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCALE = 3
CELL = 16
PLAYER_PX = (64, 64)  # top-left pixel of the player's cell
MARGIN = 26
VISIBLE_DX = range(-4, 6)  # 10 columns of cells
VISIBLE_DY = range(-4, 5)  # 9 rows


def visible(x: int, y: int, cell: tuple[int, int]) -> bool:
    return cell[0] - x in VISIBLE_DX and cell[1] - y in VISIBLE_DY


def with_grid(frame: np.ndarray, x: int, y: int, marks: dict | None = None) -> Image.Image:
    """`marks`: {(cell_x, cell_y): label} drawn in a box inside that cell (e.g. known exits)."""
    game = Image.fromarray(frame).convert("RGB").resize((160 * SCALE, 144 * SCALE), Image.NEAREST)
    img = Image.new("RGB", (game.width + MARGIN, game.height + MARGIN), (255, 255, 255))
    img.paste(game, (MARGIN, MARGIN))
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=14)
    s = CELL * SCALE
    for dx in VISIBLE_DX:
        px = MARGIN + (PLAYER_PX[0] + CELL * dx) * SCALE
        d.line([(px, MARGIN), (px, img.height)], fill=(255, 0, 0), width=1)
        d.text((px + s // 2 - 8, 5), str(x + dx), font=font, fill=(200, 0, 0))
    for dy in VISIBLE_DY:
        py = MARGIN + (PLAYER_PX[1] + CELL * dy) * SCALE
        d.line([(MARGIN, py), (img.width, py)], fill=(255, 0, 0), width=1)
        d.text((2, py + s // 2 - 8), str(y + dy), font=font, fill=(200, 0, 0))
    for (cx, cy), label in (marks or {}).items():
        if visible(x, y, (cx, cy)):
            px = MARGIN + (PLAYER_PX[0] + CELL * (cx - x)) * SCALE
            py = MARGIN + (PLAYER_PX[1] + CELL * (cy - y)) * SCALE
            d.rectangle([px + 1, py + 1, px + s - 1, py + 17], fill=(255, 255, 0), outline=(200, 0, 0))
            d.text((px + 3, py + 2), label[:6], font=font, fill=(0, 0, 0))
    return img
