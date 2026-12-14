"""Verify the ROM profile addresses on the real ROM by legitimate inputs from newgame.state.

Run with `uv run pytest -q -m rom`. The walk below is a test script, not agent behaviour.
"""

from pathlib import Path

import pytest

from pokemon_agent import rom_profile as rp
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.runner import Runner

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "roms" / "pokemon_blue.gb"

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


def _walk(r, direction, tiles):
    for _ in range(tiles):
        r.press(direction, hold_frames=16, release_frames=8)


def test_rom_is_known(runner):
    assert rp.is_known(runner)


def test_start_values(runner):
    assert rp.read_nav(runner) == rp.Nav("current", 0x26, 3, 6, "up", "none")


@pytest.mark.parametrize("direction", ["down", "right", "left", "up"])
def test_facing_follows_tap(runner, direction):
    runner.press(direction, hold_frames=2, release_frames=20)
    nav = rp.read_nav(runner)
    assert nav.facing == direction and (nav.x, nav.y) == (3, 6)


def test_xy_track_walk_and_stairs_change_map(runner):
    _walk(runner, "right", 2)
    assert (rp.read_nav(runner).x, rp.read_nav(runner).y) == (5, 6)
    _walk(runner, "up", 5)
    assert (rp.read_nav(runner).x, rp.read_nav(runner).y) == (5, 1)
    _walk(runner, "right", 2)  # second step lands on the stairs
    runner.wait(60)
    nav = rp.read_nav(runner)
    assert nav.map_id != 0x26 and nav.status == "current"
    assert nav.map_id == 0x25 and (nav.x, nav.y) == (7, 1)


def test_tile_map_shows_text_in_dialogue(runner):
    """Face the TV above the start tile and press A: the tile buffer gets text."""
    before = rp.read_tile_map(runner)
    runner.press("a", hold_frames=2, release_frames=60)
    after = rp.read_tile_map(runner)
    assert after != before and 0x79 in after  # dialogue box border tile
