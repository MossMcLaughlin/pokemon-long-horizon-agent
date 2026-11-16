"""ROM-free decoder tests on synthetic tile buffers."""

import numpy as np
import pytest

from pokemon_agent.screen import (
    BL, BR, CURSOR, CURSOR_INACTIVE, H_LINE, PROMPT, SPACE, TL, TR, V_LINE, classify_mode, decode,
)


def enc(text):
    specials = {"?": 0xE6, "!": 0xE7, ".": 0xE8, ">": CURSOR, "}": CURSOR_INACTIVE, "v": PROMPT}
    out = []
    for ch in text:
        if ch in specials and (ch != "v" or text == "v"):
            out.append(specials[ch])
        elif ch == " ":
            out.append(SPACE)
        elif ch.isupper():
            out.append(0x80 + ord(ch) - 65)
        elif ch.islower():
            out.append(0xA0 + ord(ch) - 97)
        elif ch.isdigit():
            out.append(0xF6 + int(ch))
        else:
            raise ValueError(ch)
    return out


class Screen:
    def __init__(self, fill=SPACE):
        self.g = np.full((18, 20), fill, dtype=np.uint8)

    def box(self, top, left, bottom, right):
        g = self.g
        g[top, left], g[top, right], g[bottom, left], g[bottom, right] = TL, TR, BL, BR
        g[top, left + 1 : right] = H_LINE
        g[bottom, left + 1 : right] = H_LINE
        g[top + 1 : bottom, left] = V_LINE
        g[top + 1 : bottom, right] = V_LINE
        g[top + 1 : bottom, left + 1 : right] = SPACE
        return self

    def text(self, row, col, text):
        tiles = enc(text)
        self.g[row, col : col + len(tiles)] = tiles
        return self

    def tiles(self):
        return self.g.tobytes()


def dialogue(*lines, prompt=False):
    s = Screen(fill=0x10).box(12, 0, 17, 19)
    for i, ln in enumerate(lines):
        s.text(14 + 2 * i, 1, ln)
    if prompt:
        s.text(16, 18, "v")
    return s


def test_overworld_has_no_boxes():
    s = decode(Screen(fill=0x10).tiles())
    assert s.boxes == () and classify_mode(s) == "overworld"


def test_dialogue_lines_and_prompt():
    s = decode(dialogue("Hello there!", "Welcome to the", prompt=True).tiles())
    box = s.dialogue
    assert classify_mode(s) == "dialogue"
    assert box.options == ("Hello there!", "Welcome to the") and box.prompt
    assert not s.partial


def test_menu_selected_is_cursor_line():
    s = Screen(fill=0x10).box(0, 10, 7, 19).text(2, 11, " ITEM").text(4, 11, ">SAVE").text(6, 11, " EXIT")
    r = decode(s.tiles())
    assert classify_mode(r) == "menu"
    assert r.menus[0].options == ("ITEM", "SAVE", "EXIT") and r.menus[0].selected == 1


def test_menu_without_visible_cursor_selected_is_none():
    s = Screen(fill=0x10).box(0, 10, 5, 19).text(2, 11, "}YES").text(4, 11, " NO")
    r = decode(s.tiles())
    assert r.menus[0].selected is None and r.menus[0].inactive_cursor_row == 2


def test_choice_is_menu_plus_dialogue():
    s = dialogue("Is this ok?").box(7, 14, 11, 19).text(8, 15, ">YES").text(10, 15, " NO")
    r = decode(s.tiles())
    assert classify_mode(r) == "choice"
    assert r.menus[0].options == ("YES", "NO") and r.menus[0].selected == 0


def test_naming_keyboard():
    s = Screen().box(4, 0, 14, 19)
    for i, row in enumerate([">A B C D E F G H I", " J K L M N O P Q R", " S T U V W X Y Z"]):
        s.text(5 + 2 * i, 1, row)
    s.text(1, 0, "YOUR NAME?")
    r = decode(s.tiles())
    assert classify_mode(r) == "naming" and r.free_text[0].text == "YOUR NAME?"
    assert r.menus == ()


def test_unknown_tile_marks_partial():
    s = dialogue("Hello")
    s.g[14, 6] = 0x05  # not in the character map
    r = decode(s.tiles())
    assert r.partial and r.dialogue.lines[0].text == "Hello?" and r.dialogue.lines[0].partial


def test_box_title_in_border():
    s = Screen(fill=0x10).box(0, 0, 5, 10).text(0, 3, "NAME").text(2, 1, ">NEW NAME")
    assert decode(s.tiles()).boxes[0].title == "NAME"


def test_broken_box_is_unknown():
    s = Screen(fill=0x10)
    s.g[3, 3] = TL
    r = decode(s.tiles())
    assert classify_mode(r) == "unknown" and r.issues


def test_inline_cursor_flagged():
    s = Screen().box(0, 0, 4, 19).text(1, 1, "TEXT SPEED").text(3, 1, " FAST >MEDIUM SLOW")
    assert "inline_cursor" in decode(s.tiles()).issues


def test_battle_and_transition_override():
    r = decode(dialogue("Wild thing").tiles())
    assert classify_mode(r, in_battle="wild") == "dialogue"  # battle text advances like any dialogue
    assert classify_mode(decode(bytes([0x7F] * 360)), in_battle="wild") == "battle"  # no box: animation/HUD
    assert classify_mode(r, frame=np.zeros((144, 160, 4), np.uint8)) == "transition"


def test_wrong_size_rejected():
    with pytest.raises(ValueError):
        decode(b"\x00" * 10)


def test_prompt_position_and_cell_drawn():
    from pokemon_agent.screen import cell_drawn

    r = decode(dialogue("Hi", prompt=True).tiles())
    assert r.dialogue.prompt_at == (16, 18)
    frame = np.full((144, 160, 4), 255, np.uint8)
    assert not cell_drawn(frame, 16, 18)
    frame[16 * 8 + 3, 18 * 8 + 3] = 0
    assert cell_drawn(frame, 16, 18)


def test_empty_box_being_drawn_does_not_change_mode():
    s = dialogue("Is this ok?").box(7, 14, 11, 19)  # YES/NO frame drawn, text not yet
    assert classify_mode(decode(s.tiles())) == "dialogue"
    s.text(8, 15, ">YES").text(10, 15, " NO")
    assert classify_mode(decode(s.tiles())) == "choice"


def test_hp_bars_read_from_tiles():
    t = bytearray([0x7F] * 360)
    t[2 * 20 + 3: 2 * 20 + 10] = bytes([0x62, 0x6B, 0x6B, 0x6B, 0x65, 0x63, 0x63])  # 8+8+8+2 px of 48
    assert decode(bytes(t)).hp_bars == ((2, 54),)


def test_dialogue_beside_info_panel_is_dialogue():
    from pokemon_agent.screen import ScreenRead
    page = decode(dialogue("grew to level 6!").tiles())
    panel = page.boxes[0].__class__(2, 9, 11, 19, "", (), None, None, False, False)
    assert classify_mode(ScreenRead(page.boxes + (panel,), ()), in_battle="trainer") == "dialogue"


def test_item_quantity_and_price_lines_belong_to_the_item_above():
    from pokemon_agent.screen import Box, Line
    box = Box(2, 4, 12, 19, "", (Line(4, " POKé BALL", False), Line(5, "         × 5", False),
                                  Line(6, " CANCEL", False)), cursor_row=4, inactive_cursor_row=None,
              prompt=False, inline_cursor=False, cursor_col=5)
    assert box.options == ("POKé BALL × 5", "CANCEL") and box.selected == 0
    shop = Box(2, 4, 12, 19, "", (Line(4, " POKé BALL", False), Line(5, "        ¥200", False)), cursor_row=None,
               inactive_cursor_row=None, prompt=False, inline_cursor=False)
    assert shop.options == ("POKé BALL ¥200",)


def test_party_screen_is_a_menu_of_names_with_hp():
    """Rows as dumped from the real party screen (switching in battle): names on even rows from column 3, the HP bar
    and HP on the row below, ▶ at column 0 of that row."""
    from pokemon_agent.screen import CHARMAP, CURSOR, WIDTH, decode
    enc = {v: k for k, v in CHARMAP.items() if len(v) == 1}
    rows = [" " * 20 for _ in range(18)]
    rows[0], rows[1] = "   CHARMANDER  6    ", "    ......... 21/ 21"
    rows[2], rows[3] = "   RATTATA     3    ", "    ......... 15/ 15"
    tiles = bytearray(b"".join(bytes(enc.get(ch, 0x7F) for ch in row) for row in rows))
    tiles[1 * WIDTH] = CURSOR
    (menu,) = decode(bytes(tiles)).menus
    assert menu.options == ("CHARMANDER 21/21", "RATTATA 15/15") and menu.selected == 0


def test_a_menu_over_a_partly_covered_box_is_still_a_menu():
    from pokemon_agent.screen import Box, Line, ScreenRead, classify_mode
    bag = Box(2, 4, 12, 19, "", (Line(4, " POTION", False), Line(5, "         × 1", False), Line(6, " CANCEL", False)),
              cursor_row=4, inactive_cursor_row=None, prompt=False, inline_cursor=False, cursor_col=5)
    assert classify_mode(ScreenRead((bag,), (), ("broken_box_at_0_10",))) == "menu"  # START menu under the bag
    assert classify_mode(ScreenRead((), (), ("broken_box_at_0_10",))) == "unknown"
