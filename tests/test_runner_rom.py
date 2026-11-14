"""Runner tests against the real ROM. Run with `uv run pytest -q -m rom`."""

from pathlib import Path

import pytest

from pokemon_agent.runner import BUTTONS, Runner

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
H_JOY_INPUT = 0xFFF8  # raw joypad byte the game latches each VBlank (test-only read)
BUTTON_BITS = {"a": 1, "b": 2, "select": 4, "start": 8, "right": 16, "left": 32, "up": 64, "down": 128}

pytestmark = [
    pytest.mark.rom,
    pytest.mark.skipif(not ROM.exists(), reason="ROM not present"),
]


@pytest.fixture
def runner():
    r = Runner.open(ROM)
    r.wait(1500)  # title screen
    yield r
    r.close()


def _joypad_while_held(runner, button):
    """INSTRUMENTED-FIXTURE: hold one frame via the raw emulator and read the latched byte.

    The Runner never leaves a button held between commands, so the only way to see the
    game's view mid-hold is to step inside a press here. Releases before returning.
    """
    emu = runner._emu
    emu.button_press(button)
    try:
        emu.tick(1, False)
        return runner.read_bytes(H_JOY_INPUT)[0]
    finally:
        emu.button_release(button)
        emu.tick(1, False)


@pytest.mark.parametrize("button", BUTTONS)
def test_r01_press_reaches_game_and_nothing_stays_held(runner, button):
    """R01: the game sees each button while held, and nothing stays held after press()."""
    assert _joypad_while_held(runner, button) == BUTTON_BITS[button]
    res = runner.press(button, hold_frames=2, release_frames=1)
    assert res.frames == 3 and res.inputs == (button,) and not res.stopped
    assert runner.read_bytes(H_JOY_INPUT)[0] == 0
    runner.wait(5)
    assert runner.read_bytes(H_JOY_INPUT)[0] == 0


def test_wait_advances_exact_frames(runner):
    before = runner.frame_count
    res = runner.wait(37)
    assert res.frames == 37 and runner.frame_count == before + 37 and not res.stopped


def test_capture_is_frozen_copy(runner):
    cap = runner.capture()
    assert cap.frame.shape == (144, 160, 4)
    snapshot = cap.frame.copy()
    runner.wait(300)  # title animation changes the screen
    assert (cap.frame == snapshot).all()
    assert not (runner.capture().frame == snapshot).all()


def test_close_writes_no_save_file():
    r = Runner.open(ROM)
    r.wait(10)
    r.close()
    assert not any(ROM.parent.glob("*.ram")) and not any(ROM.parent.glob("*.sav"))


def test_r02_save_restore_bumps_epoch_and_rejects_stale(runner, tmp_path):
    """R02: restore returns the saved screen, bumps epoch, and old-epoch actions send nothing."""
    path = tmp_path / "title.state"
    runner.save_state(path)
    saved = runner.capture()
    runner.press("start", hold_frames=2, release_frames=60)  # leave the title screen
    assert not (runner.capture().frame == saved.frame).all()

    new_ref = runner.load_state(path)
    after = runner.capture()
    assert new_ref == (saved.epoch + 1, runner.step)
    assert after.frame_count > saved.frame_count  # PyBoy frame_count is a session counter, not saved
    assert (after.frame == saved.frame).all()

    frames_before = runner.frame_count
    stale = runner.press("start", hold_frames=2, release_frames=1, epoch=saved.epoch)
    assert stale.rejected and stale.frames == 0 and stale.inputs == ()
    assert runner.frame_count == frames_before
    assert runner.read_bytes(H_JOY_INPUT)[0] == 0
    assert (runner.capture().frame == saved.frame).all()
