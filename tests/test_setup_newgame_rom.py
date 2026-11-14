"""INSTRUMENTED-FIXTURE tests for setup_newgame (A10). Run with `uv run pytest -q -m rom`.

Reads RAM directly to verify the fixture; none of these reads reach the agent.
"""

from pathlib import Path

import pytest

from pokemon_agent.fixtures.setup_newgame import (
    REDS_HOUSE_2F,
    W_OPTIONS,
    setup_newgame,
)
from pokemon_agent.rom_profile import CUR_MAP as W_CUR_MAP
from pokemon_agent.runner import Runner

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
W_FACING, W_YX = 0xC109, 0xD361  # unverified profile rows; enough to show the player responds

pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]


@pytest.fixture(scope="module")
def newgame(tmp_path_factory):
    path = tmp_path_factory.mktemp("ng") / "newgame.state"
    with Runner.open(ROM) as r:
        info = setup_newgame(r, path)
    return path, info


def test_fixture_reports_settings(newgame):
    _, info = newgame
    assert (info["text_speed"], info["battle_animation"]) == ("FAST", "OFF")
    assert (info["player_name"], info["rival_name"]) == ("BLUE", "RED")


def test_state_loads_in_bedroom_and_player_is_controllable(newgame):
    path, _ = newgame
    with Runner.open(ROM) as r:
        r.load_state(path)
        assert r.read_bytes(W_CUR_MAP)[0] == REDS_HOUSE_2F
        assert r.read_bytes(W_OPTIONS)[0] == 0x81
        y, x = r.read_bytes(W_YX, 2)
        r.press("left", hold_frames=2, release_frames=30)  # tap: turn only
        assert r.read_bytes(W_FACING)[0] == 8 and tuple(r.read_bytes(W_YX, 2)) == (y, x)
        r.press("left", hold_frames=16, release_frames=30)  # hold: one tile
        assert tuple(r.read_bytes(W_YX, 2)) == (y, x - 1)


def test_fixture_is_deterministic(newgame, tmp_path):
    path, _ = newgame
    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "again.state")
    assert (tmp_path / "again.state").read_bytes() == path.read_bytes()


def test_refuses_to_overwrite(tmp_path):
    out = tmp_path / "s.state"
    out.write_bytes(b"keep")
    with Runner.open(ROM) as r, pytest.raises(FileExistsError):
        setup_newgame(r, out)
    assert out.read_bytes() == b"keep"
