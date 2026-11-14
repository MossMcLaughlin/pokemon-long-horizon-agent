"""Decoder on real screens. Run with `uv run pytest -q -m rom`."""

from pathlib import Path

import pytest

from pokemon_agent.fixtures.setup_newgame import (
    PROMPT_ARROW, _dialogue_until, _press, _wait_text, screen_text, setup_newgame,
)
from pokemon_agent.rom_profile import read_nav, read_tile_map
from pokemon_agent.runner import Runner
from pokemon_agent.screen import classify_mode, decode

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]


def read(r):
    s = decode(read_tile_map(r))
    return s, classify_mode(s, r.capture().frame, read_nav(r).in_battle)


@pytest.fixture(scope="module")
def intro_screens():
    """Walk the intro once, recording decoded screens at each stage."""
    seen = {}
    with Runner.open(ROM) as r:
        r.wait(1500)
        _press(r, "start")
        _wait_text(r, ">NEW GAME")
        seen["main_menu"] = read(r)
        _press(r, "down")
        _wait_text(r, ">OPTION")
        _press(r, "a")
        _wait_text(r, "TEXT SPEED")
        seen["options"] = read(r)
        _press(r, "b")
        _wait_text(r, ">NEW GAME")
        _press(r, "a")
        for _ in range(500):
            if PROMPT_ARROW in read_tile_map(r)[240:]:
                break
            r.wait(2)
        seen["oak_page"] = read(r)
        _dialogue_until(r, lambda: "NEW NAME" in screen_text(r), "name menu")
        _wait_text(r, "NEW NAME")
        seen["name_menu"] = read(r)
        _press(r, "a")
        _wait_text(r, "lower case")
        seen["keyboard"] = read(r)
    return seen


def test_main_menu(intro_screens):
    s, mode = intro_screens["main_menu"]
    assert mode == "menu" and s.menus[0].options == ("NEW GAME", "OPTION") and s.menus[0].selected == 0


def test_options_screen_flags_inline_cursor(intro_screens):
    s, mode = intro_screens["options"]
    assert mode == "menu" and "inline_cursor" in s.issues


def test_oak_page(intro_screens):
    s, mode = intro_screens["oak_page"]
    assert mode == "dialogue" and s.dialogue.prompt
    assert s.dialogue.options == ("Hello there!", "Welcome to the") and not s.partial


def test_name_menu_is_choice(intro_screens):
    s, mode = intro_screens["name_menu"]
    assert mode == "choice"
    assert s.menus[0].title == "NAME" and s.menus[0].options == ("NEW NAME", "BLUE", "GARY", "JOHN")
    assert s.menus[0].selected == 0


def test_keyboard_is_naming(intro_screens):
    s, mode = intro_screens["keyboard"]
    assert mode == "naming" and "YOUR NAME?" in [ln.text for ln in s.free_text]


@pytest.fixture(scope="module")
def state(tmp_path_factory):
    path = tmp_path_factory.mktemp("ng") / "newgame.state"
    with Runner.open(ROM) as r:
        setup_newgame(r, path)
    return path


def test_bedroom_start_menu_and_stairs_transition(state):
    with Runner.open(ROM) as r:
        r.load_state(state)
        assert read(r)[1] == "overworld"
        r.press("start", hold_frames=2, release_frames=30)
        s, mode = read(r)
        assert mode == "menu" and s.menus[0].options[0] == "POKéMON" and s.menus[0].selected == 0
        r.press("b", hold_frames=2, release_frames=30)
        assert read(r)[1] == "overworld"
        for direction, tiles in [("right", 2), ("up", 5), ("right", 2)]:
            for _ in range(tiles):
                r.press(direction, hold_frames=16, release_frames=1)
        modes = []
        for _ in range(40):
            modes.append(read(r)[1])
            r.wait(4)
        assert "transition" in modes and modes[-1] == "overworld"
