"""A11 screen map on the ROM: walkability equals PyBoy's own collision grid (test-only use of
the game wrapper, to check our reads), exits and people land on the right cells."""

from pathlib import Path

import pytest

from pokemon_agent.options import execute, Option
from pokemon_agent.state import AgentState
from pokemon_agent.environment import observe
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.runner import Runner

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]


def _matches_pyboy(r, smap):
    col = r._emu.game_wrapper.game_area_collision()  # 18x20, one value per 8x8 tile
    for dy in range(-4, 5):
        for dx in range(-4, 6):
            want = bool(col[9 + 2 * dy, 8 + 2 * dx])  # bottom-left tile of the cell
            ch = smap.cells[(smap.x + dx, smap.y + dy)]
            if ch in (".", "#"):
                assert (ch == ".") == want, (dx, dy)


def test_screen_map_bedroom_downstairs_outside(tmp_path):
    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        st = AgentState()
        obs = observe(r)
        smap = obs.screen_map
        assert (7, 1) not in smap.cells  # stairs are off screen from the start (rows 2-10 visible)
        assert smap.walkable((3, 7)) and smap.path((6, 3)) is not None
        _matches_pyboy(r, smap)
        execute(r, Option("go", target=(7, 1)), r.epoch, st.memory)  # the stairs
        r.wait(30)
        smap = observe(r).screen_map
        assert (5, 4) in smap.people()  # Mom
        from pokemon_agent.rom_profile import read_exit_cells
        assert {(2, 7), (3, 7), (7, 1)} == set(read_exit_cells(r))  # front door mats + stairs
        assert smap.doors() == [(7, 1)]  # the stairs under the player; the mats are off screen
        _matches_pyboy(r, smap)
        execute(r, Option("go", target=(3, 7)), r.epoch, st.memory)  # the front door mat
        r.wait(30)
        smap = observe(r).screen_map
        assert (5, 5) in smap.doors()  # own front door, seen from outside
        _matches_pyboy(r, smap)
