"""INSTRUMENTED-FIXTURE: scripted new game -> fixtures/states/newgame.state (A10).

Presses through title, Options (text FAST, battle animation OFF) and Oak's intro
with the first preset names, then saves once the bedroom is on screen and still.
Each step waits for its screen text within a frame budget and fails loudly
otherwise. The final RAM checks are fixture-only reads; the agent never sees them.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from pokemon_agent.runner import Runner

TILE_MAP = 0xC3A0  # 20x18 screen tiles (wTileMap)
TEXT_BOX = slice(12 * 20, 18 * 20)  # bottom six rows
PROMPT_ARROW = 0xEE  # ▼
TEXT_BOX_CORNER = 0x79  # top-left border tile of the dialogue box
BOOT_FRAMES = 1500  # title screen is up by then with no input (see STATUS facts)
POLL = 4
STABLE_FRAMES = 30

# Fixture-only verification reads (pret/pokered symbols).
W_OPTIONS, OPTIONS_FAST_NO_ANIM = 0xD355, 0x81
W_PLAYER_NAME, W_RIVAL_NAME = 0xD158, 0xD34A
W_CUR_MAP, REDS_HOUSE_2F = 0xD35E, 0x26

_CHARS = {0x7F: " ", 0xED: ">", 0xE8: ".", 0xE6: "?", 0xE7: "!"}
_CHARS.update({0x80 + i: chr(65 + i) for i in range(26)})
_CHARS.update({0xA0 + i: chr(97 + i) for i in range(26)})


class FixtureError(RuntimeError):
    pass


def _encode(name: str) -> bytes:
    return bytes(0x80 + ord(c) - 65 for c in name) + b"\x50"


def screen_text(runner: Runner) -> str:
    """Tile buffer as 18 text rows joined by newlines; unknown tiles become '.'."""
    tiles = runner.read_bytes(TILE_MAP, 360)
    return "\n".join(
        "".join(_CHARS.get(t, ".") for t in tiles[row * 20 : (row + 1) * 20]) for row in range(18)
    )


def _wait_for(runner: Runner, what: str, pred, max_frames: int) -> None:
    waited = 0
    while not pred():
        if waited >= max_frames:
            raise FixtureError(f"timed out after {waited} frames waiting for {what}\n{screen_text(runner)}")
        runner.wait(POLL)
        waited += POLL


def _screen_still(runner: Runner) -> bool:
    before = runner.capture().frame
    runner.wait(POLL)
    return np.array_equal(before, runner.capture().frame)


def _wait_text(runner: Runner, text: str, max_frames: int = 600) -> None:
    """Wait for `text` in the tile buffer, then for the rendered screen to stop changing.

    The tile buffer is written a few frames before the screen shows it and the menu
    starts reading input; a press in that gap is ignored (measured: ready after 4 frames).
    """
    _wait_for(runner, repr(text), lambda: text in screen_text(runner), max_frames)
    _wait_for(runner, f"screen still after {text!r}", lambda: _screen_still(runner), 120)


def _press(runner: Runner, button: str) -> None:
    runner.press(button, hold_frames=2, release_frames=4)


def _dialogue_until(runner: Runner, done, what: str, max_frames: int = 4000) -> None:
    """Press A only when the ▼ prompt shows, until `done()` or the budget runs out."""
    start = runner.frame_count
    while not done():
        if runner.frame_count - start > max_frames:
            raise FixtureError(f"dialogue did not reach {what} within {max_frames} frames\n{screen_text(runner)}")
        if PROMPT_ARROW in runner.read_bytes(TILE_MAP, 360)[TEXT_BOX]:
            _press(runner, "a")
        else:
            runner.wait(POLL)


def _pick_first_preset(runner: Runner, preset: str) -> None:
    _wait_text(runner, f" {preset}")
    _press(runner, "down")
    _wait_text(runner, f">{preset}", 60)
    _press(runner, "a")


def _settled_overworld(runner: Runner) -> bool:
    """No text box, screen not blank, and unchanged for STABLE_FRAMES."""
    if runner.read_bytes(TILE_MAP + 12 * 20)[0] == TEXT_BOX_CORNER:
        return False
    first = runner.capture().frame
    if (first == first[0, 0]).all():
        return False
    runner.wait(STABLE_FRAMES)
    return np.array_equal(first, runner.capture().frame)


def setup_newgame(runner: Runner, out: Path) -> dict:
    """Drive a freshly booted runner to the bedroom and save the state to `out`."""
    out = Path(out)
    if out.exists():
        raise FileExistsError(out)
    runner.wait(BOOT_FRAMES)
    _press(runner, "start")
    _wait_text(runner, ">NEW GAME")

    _press(runner, "down")
    _wait_text(runner, ">OPTION", 60)
    _press(runner, "a")
    _wait_text(runner, "TEXT SPEED")
    _press(runner, "left")
    _wait_text(runner, ">FAST", 60)
    _press(runner, "down")
    _press(runner, "right")
    _wait_text(runner, ">OFF", 60)
    _press(runner, "b")
    _wait_text(runner, ">NEW GAME")
    _press(runner, "a")

    _dialogue_until(runner, lambda: "NEW NAME" in screen_text(runner), "player name menu")
    _pick_first_preset(runner, "BLUE")
    _dialogue_until(runner, lambda: "NEW NAME" in screen_text(runner), "rival name menu")
    _pick_first_preset(runner, "RED")
    _dialogue_until(runner, lambda: _settled_overworld(runner), "settled bedroom")

    checks = {
        "options": runner.read_bytes(W_OPTIONS)[0] == OPTIONS_FAST_NO_ANIM,
        "player_name": runner.read_bytes(W_PLAYER_NAME, 5) == _encode("BLUE"),
        "rival_name": runner.read_bytes(W_RIVAL_NAME, 4) == _encode("RED"),
        "map": runner.read_bytes(W_CUR_MAP)[0] == REDS_HOUSE_2F,
    }
    if not all(checks.values()):
        raise FixtureError(f"verification failed: {checks}")
    runner.save_state(out)
    return {"state": str(out), "frames": runner.frame_count, "text_speed": "FAST", "battle_animation": "OFF",
            "player_name": "BLUE", "rival_name": "RED"}
