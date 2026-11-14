"""Navigation skill on the real ROM. Run with `uv run pytest -q -m rom`."""

from pathlib import Path

import pytest

from pokemon_agent.environment import observe
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.navigation import explore, navigate_to, take_warp
from pokemon_agent.runner import Runner

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]
BEDROOM = 0x26


@pytest.fixture(scope="module")
def state(tmp_path_factory):
    path = tmp_path_factory.mktemp("ng") / "newgame.state"
    with Runner.open(ROM) as r:
        setup_newgame(r, path)
    return path


def explore_until_exit(r, mem, max_skills=12):
    for i in range(max_skills):
        for d in ("right", "up", "left", "down"):
            res = explore(r, mem, d)
            if observe(r).nav.map_id != BEDROOM:
                return res
    return None


def test_exploration_finds_stairs_and_records_warp(state):
    with Runner.open(ROM) as r:
        r.load_state(state)
        mem = SpatialMemory()
        res = explore_until_exit(r, mem)
        assert res is not None and res.reason == "scene_transition"
        warps = mem.map(BEDROOM).warps
        assert len(warps) == 1
        (x, y, d), (to_map, tx, ty) = next(iter(warps.items()))
        assert to_map == observe(r).nav.map_id and (tx, ty) == (observe(r).nav.x, observe(r).nav.y)
        assert len(mem.map(BEDROOM).visited) >= 15


def test_navigate_to_known_cell_and_take_warp(state):
    with Runner.open(ROM) as r:
        r.load_state(state)
        mem = SpatialMemory()
        explore_until_exit(r, mem)
        r.load_state(state)  # back to the bedroom start, memory kept
        (wx, wy, wd), _ = next(iter(mem.map(BEDROOM).warps.items()))
        res = navigate_to(r, mem, (3, 2))
        assert (res.status, res.reason) == ("completed", "arrived")
        nav = observe(r).nav
        assert (nav.x, nav.y) == (3, 2)
        res = take_warp(r, mem, BEDROOM, (wx, wy), wd)
        assert res.status == "completed" and observe(r).nav.map_id != BEDROOM


def test_navigate_without_known_path_fails_honestly(state):
    with Runner.open(ROM) as r:
        r.load_state(state)
        res = navigate_to(r, SpatialMemory(), (9, 9))
        assert (res.status, res.reason, res.actions) == ("failed", "no_known_path", [])
