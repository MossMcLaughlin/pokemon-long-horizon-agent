"""Decode the 20x18 on-screen tile buffer (A1) into boxes, text, cursor and mode.

Pure functions over the 360 tile ids. Reads only what is currently displayed.
Unknown tiles decode to '?' and mark their line partial. Nothing is guessed:
a menu without a visible ▶ has `selected = None`, never "the first option".
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

WIDTH, HEIGHT = 20, 18

# Box drawing tiles.
TL, H_LINE, TR, V_LINE, BL, BR = 0x79, 0x7A, 0x7B, 0x7C, 0x7D, 0x7E
SPACE = 0x7F
CURSOR, CURSOR_INACTIVE, PROMPT = 0xED, 0xEC, 0xEE  # ▶ ▷ ▼

CHARMAP: dict[int, str] = {SPACE: " ", CURSOR: "▶", CURSOR_INACTIVE: "▷", PROMPT: "▼"}
CHARMAP.update({0x80 + i: chr(ord("A") + i) for i in range(26)})
CHARMAP.update({0xA0 + i: chr(ord("a") + i) for i in range(26)})
CHARMAP.update({0xF6 + i: str(i) for i in range(10)})
CHARMAP.update({
    0x9A: "(", 0x9B: ")", 0x9C: ":", 0x9D: ";", 0x9E: "[", 0x9F: "]",
    0xBA: "é", 0xBB: "'d", 0xBC: "'l", 0xBD: "'s", 0xBE: "'t", 0xBF: "'v",
    0xE0: "'", 0xE1: "PK", 0xE2: "MN", 0xE3: "-", 0xE4: "'r", 0xE5: "'m",
    0xE6: "?", 0xE7: "!", 0xE8: ".", 0xEF: "♂", 0xF0: "¥", 0xF1: "×",
    0xF2: ".", 0xF3: "/", 0xF4: ",", 0xF5: "♀",
})
UNKNOWN_CHAR = "?"


@dataclass(frozen=True)
class BorderStyle:
    tl: int
    top: int
    tr: int
    left: frozenset[int]  # side tiles, including any separator junctions
    right: frozenset[int]
    bl: int
    bottom: int
    br: int
    separator_left: int | None = None  # rows starting with this tile are rules, not text


# Text boxes, menus, dialogue.
TEXT_BORDER = BorderStyle(TL, H_LINE, TR, frozenset({V_LINE}), frozenset({V_LINE}), BL, H_LINE, BR)
# Full-screen info pages (Pokédex entry shown when inspecting a starter ball).
PAGE_BORDER = BorderStyle(0x63, 0x64, 0x65, frozenset({0x66, 0x68}), frozenset({0x67, 0x6A}), 0x6C, 0x6F, 0x6E,
                          separator_left=0x68)
BORDER_STYLES = (TEXT_BORDER, PAGE_BORDER)
_BORDER = {t for b in BORDER_STYLES for t in (b.tl, b.top, b.tr, b.bl, b.bottom, b.br, *b.left, *b.right)}

MODES = ("overworld", "dialogue", "choice", "menu", "naming", "battle", "transition", "unknown")


@dataclass(frozen=True)
class Line:
    row: int
    text: str  # cursor/prompt glyphs removed, trailing spaces stripped
    partial: bool  # contains a tile outside the character map


@dataclass(frozen=True)
class Box:
    top: int
    left: int
    bottom: int
    right: int
    title: str  # text embedded in the top border, if any
    lines: tuple[Line, ...]  # non-empty interior rows
    cursor_row: int | None  # screen row holding ▶
    inactive_cursor_row: int | None  # screen row holding ▷
    prompt: bool  # ▼ in the tile buffer inside this box
    inline_cursor: bool  # ▶ not at the line start (e.g. options screen); option split unknown
    prompt_at: tuple[int, int] | None = None  # (row, col) of ▼

    @property
    def is_dialogue(self) -> bool:
        """A full-width box reaching the bottom row: text pages advanced with A."""
        return self.left == 0 and self.right == WIDTH - 1 and self.bottom == HEIGHT - 1

    @property
    def is_menu(self) -> bool:
        return self.cursor_row is not None or self.inactive_cursor_row is not None

    @property
    def is_keyboard(self) -> bool:
        """A grid of single letters separated by spaces (naming screen)."""
        grid_rows = sum(1 for ln in self.lines if _single_char_tokens(ln.text) >= 8)
        return grid_rows >= 3

    @property
    def options(self) -> tuple[str, ...]:
        return tuple(ln.text.strip() for ln in self.lines)

    @property
    def selected(self) -> int | None:
        """Index into `options` of the line with ▶, or None if no ▶ is visible."""
        for i, ln in enumerate(self.lines):
            if ln.row == self.cursor_row:
                return i
        return None


@dataclass(frozen=True)
class ScreenRead:
    boxes: tuple[Box, ...]
    free_text: tuple[Line, ...]  # text runs outside any box (e.g. "YOUR NAME?")
    issues: tuple[str, ...] = field(default=())

    @property
    def dialogue(self) -> Box | None:
        return next((b for b in self.boxes if b.is_dialogue), None)

    @property
    def menus(self) -> tuple[Box, ...]:
        return tuple(b for b in self.boxes if b.is_menu and not b.is_keyboard)

    @property
    def partial(self) -> bool:
        lines = [ln for b in self.boxes for ln in b.lines] + list(self.free_text)
        return any(ln.partial for ln in lines)


def _single_char_tokens(text: str) -> int:
    return sum(1 for tok in text.split(" ") if len(tok) == 1)


def _decode(tiles) -> tuple[str, bool]:
    chars, partial = [], False
    for t in tiles:
        ch = CHARMAP.get(t)
        if ch is None:
            ch, partial = UNKNOWN_CHAR, True
        chars.append(ch)
    return "".join(chars), partial


def _grid(tiles: bytes) -> np.ndarray:
    if len(tiles) != WIDTH * HEIGHT:
        raise ValueError(f"expected {WIDTH * HEIGHT} tiles, got {len(tiles)}")
    return np.frombuffer(bytes(tiles), dtype=np.uint8).reshape(HEIGHT, WIDTH)


def _box_at(g: np.ndarray, top: int, left: int, st: BorderStyle) -> Box | None:
    right = next((c for c in range(left + 1, WIDTH) if g[top, c] == st.tr), None)
    if right is None or any(g[top, c] in (st.tl, st.bl, st.br, *st.left) for c in range(left + 1, right)):
        return None
    bottom = next((r for r in range(top + 1, HEIGHT) if g[r, left] == st.bl), None)
    if bottom is None or g[bottom, right] != st.br:
        return None
    if any(g[r, left] not in st.left or g[r, right] not in st.right for r in range(top + 1, bottom)):
        return None
    if any(g[bottom, c] != st.bottom for c in range(left + 1, right)):
        return None

    title_tiles = [t for t in g[top, left + 1 : right] if t != st.top]
    title = _decode(title_tiles)[0].strip()
    lines, cursor_row, inactive_row, prompt, inline, prompt_at = [], None, None, False, False, None
    for r in range(top + 1, bottom):
        if st.separator_left is not None and g[r, left] == st.separator_left:
            continue
        interior = list(g[r, left + 1 : right])
        if CURSOR in interior:
            cursor_row = r
            first = next(i for i, t in enumerate(interior) if t != SPACE)
            inline = inline or interior[first] != CURSOR or interior.count(CURSOR) > 1
        if CURSOR_INACTIVE in interior:
            inactive_row = r
        if PROMPT in interior:
            prompt, prompt_at = True, (r, left + 1 + interior.index(PROMPT))
        raw, partial = _decode(interior)
        text = raw.replace("▶", " ").replace("▷", " ").replace("▼", " ").rstrip()
        if text.strip():
            lines.append(Line(r, text, partial))
    return Box(top, left, bottom, right, title, tuple(lines), cursor_row, inactive_row, prompt, inline, prompt_at)


def decode(tiles: bytes) -> ScreenRead:
    """Find bordered boxes and free text on the tile buffer."""
    g = _grid(tiles)
    boxes, issues = [], []
    covered = np.zeros_like(g, dtype=bool)
    for style in BORDER_STYLES:
        for r, c in zip(*np.nonzero(g == style.tl)):
            box = _box_at(g, int(r), int(c), style)
            if box is None:
                issues.append(f"broken_box_at_{r}_{c}")
                continue
            boxes.append(box)
            covered[box.top : box.bottom + 1, box.left : box.right + 1] = True

    free = []
    for r in range(HEIGHT):
        run: list[int] = []
        for c in range(WIDTH + 1):
            t = g[r, c] if c < WIDTH else None
            if t is not None and not covered[r, c] and t in CHARMAP and t not in _BORDER:
                run.append(t)
                continue
            text = _decode(run)[0].strip()
            if sum(ch.isalpha() for ch in text) >= 2:
                free.append(Line(r, text, False))
            run = []
    if any(b.inline_cursor for b in boxes):
        issues.append("inline_cursor")
    return ScreenRead(tuple(boxes), tuple(free), tuple(issues))


def cell_drawn(frame: np.ndarray, row: int, col: int) -> bool:
    """The 8x8 screen cell at (row, col) is not a single flat colour in the rendered frame.

    The tile buffer is copied to the screen over several frames, so a tile can be in
    the buffer before a player could see it.
    """
    cell = frame[row * 8 : (row + 1) * 8, col * 8 : (col + 1) * 8]
    return not bool((cell == cell[0, 0]).all())


def is_blank(frame: np.ndarray) -> bool:
    """Whole frame one colour: a fade or scene transition."""
    return bool((frame == frame[0, 0]).all())


def classify_mode(screen: ScreenRead, frame: np.ndarray | None = None, in_battle: str | None = None) -> str:
    """Mode from what is displayed. `in_battle` is the A2 battle flag ("none"/"wild"/"trainer")."""
    if in_battle in ("wild", "trainer"):
        return "battle"
    if frame is not None and is_blank(frame):
        return "transition"
    if any(b.is_keyboard for b in screen.boxes):
        return "naming"
    if screen.issues and any(i.startswith("broken_box") for i in screen.issues):
        return "unknown"
    dialogue, menus = screen.dialogue, screen.menus
    # An empty non-dialogue box is still being drawn (e.g. YES/NO before its text); it
    # carries no information yet, so it does not change the mode.
    boxes = [b for b in screen.boxes if b.is_dialogue or b.lines or b.is_menu or b.prompt]
    if menus and dialogue is not None:
        return "choice"
    if menus:
        return "menu"
    if dialogue is not None and len(boxes) == 1:
        return "dialogue"
    if not boxes and not screen.free_text:
        return "overworld"
    return "unknown"
