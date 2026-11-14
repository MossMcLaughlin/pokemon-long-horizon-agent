"""Regression scenarios R03-R05 for step(). Run with `uv run pytest -q -m rom`."""

from pathlib import Path

import pytest

from pokemon_agent.controller import step
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.runner import Runner

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]


@pytest.fixture(scope="module")
def state(tmp_path_factory):
    path = tmp_path_factory.mktemp("ng") / "newgame.state"
    with Runner.open(ROM) as r:
        setup_newgame(r, path)
    return path


@pytest.fixture
def runner(state):
    r = Runner.open(ROM)
    r.load_state(state)
    yield r
    r.close()


def go(r, direction):
    return step(r, direction, epoch=r.epoch)


def nav(res):
    n = res.after.nav
    return (n.map_id, n.x, n.y, n.facing)


def test_r03_step_while_facing_away_is_turn_only(runner):
    res = go(runner, "right")  # starts facing up
    assert (res.termination, res.reason, res.outcomes) == ("completed", "turn_only", ("turn_only",))
    assert nav(res) == (0x26, 3, 6, "right") and res.inputs == ("right",)
    res = go(runner, "right")
    assert res.reason == "position_changed" and nav(res) == (0x26, 4, 6, "right")


def test_r04_step_into_wall_is_no_progress_and_not_permanent(runner):
    res = go(runner, "up")  # facing up at the TV
    assert (res.termination, res.outcomes) == ("no_progress", ("possible_blockage",))
    assert nav(res) == (0x26, 3, 6, "up")
    assert go(runner, "up").termination == "no_progress"  # retry is allowed, still honest
    assert go(runner, "left").reason == "turn_only"
    assert go(runner, "left").reason == "position_changed"


def test_r05_stairs_are_scene_transition(runner):
    for d in ["right", "right", "right", "up", "up", "up", "up", "up", "up", "right", "right"]:
        res = go(runner, d)
        assert res.termination == "completed", (d, res.reason)
    res = go(runner, "right")  # onto the stairs
    assert (res.termination, res.reason) == ("interrupted", "scene_transition")
    assert "map_changed" in res.outcomes
    assert res.after.mode == "overworld" and res.after.nav.status == "current"
    assert nav(res)[:3] == (0x25, 7, 1)
    # The game ignores input for ~24 frames after a warp; nothing on screen shows it.
    # step must say so honestly (no wall claimed), and the next attempt works.
    first = go(runner, "down")
    if first.termination != "completed":
        assert (first.reason, first.outcomes) == ("input_ignored", ("input_ignored",))
        first = go(runner, "down")
    assert first.termination == "completed"


def test_step_rejected_when_menu_open(runner):
    runner.press("start", hold_frames=2, release_frames=30, epoch=runner.epoch)
    frames = runner.frame_count
    res = go(runner, "down")
    assert (res.termination, res.reason) == ("rejected", "precondition_mode_menu")
    assert runner.frame_count == frames and res.inputs == ()


def test_stale_epoch_after_restore_rejected(runner, state):
    old = runner.epoch
    runner.load_state(state)
    frames = runner.frame_count
    res = step(runner, "right", epoch=old)
    assert res.termination == "rejected" and runner.frame_count == frames
