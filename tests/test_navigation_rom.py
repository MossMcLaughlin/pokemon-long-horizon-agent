"""Navigation skill on the real ROM. Run with `uv run pytest -q -m rom`."""

from pathlib import Path

import pytest

from pokemon_agent.environment import observe
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.navigation import explore, go_to, navigate_to, take_warp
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
    """Explore until an exit is in view, then GO to it (explore itself never steps on doors)."""
    for _ in range(max_skills):
        for d in ("right", "up", "left", "down"):
            smap = observe(r).screen_map
            doors = [c for c in smap.doors() if c != (smap.x, smap.y)]
            if doors:
                return go_to(r, mem, doors[0])
            explore(r, mem, d)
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


def test_explore_stops_without_stepping_on_doors(state):
    with Runner.open(ROM) as r:
        r.load_state(state)
        mem = SpatialMemory()
        for d in ("up", "right", "up", "right"):
            res = explore(r, mem, d)
            assert observe(r).nav.map_id == BEDROOM  # never stumbles through the stairs
            assert res.steps <= 24 and res.reason != "no_progress"
        assert any(observe(r).screen_map.doors())  # the stairs came into view


def test_navigate_to_known_cell_and_take_warp(state):
    with Runner.open(ROM) as r:
        r.load_state(state)
        mem = SpatialMemory()
        explore_until_exit(r, mem)
        r.load_state(state)  # back to the bedroom start, memory kept
        (wx, wy, wd), _ = next(iter(mem.map(BEDROOM).warps.items()))
        start = (observe(r).nav.x, observe(r).nav.y)
        dist = mem.reachable(BEDROOM, start)
        goal = max(dist, key=lambda c: (dist[c], c))  # the furthest cell memory knows a path to
        res = navigate_to(r, mem, goal)
        assert (res.status, res.reason) == ("completed", "arrived") and res.steps == dist[goal]
        nav = observe(r).nav
        assert (nav.x, nav.y) == goal
        res = take_warp(r, mem, BEDROOM, (wx, wy), wd)
        assert res.status == "completed" and observe(r).nav.map_id != BEDROOM


def test_navigate_without_known_path_fails_honestly(state):
    with Runner.open(ROM) as r:
        r.load_state(state)
        res = navigate_to(r, SpatialMemory(), (9, 9))
        assert (res.status, res.reason, res.actions) == ("failed", "no_known_path", [])


def test_explore_and_go_leave_the_house_and_find_another_building(state):
    """Regression for the M05 runs: downstairs, exploring down brings the front door into view;
    GO takes it; outside, exploring finds another door and GO enters a different building."""
    import sys

    sys.path.insert(0, str(Path(__file__).parent))
    from routes import walk

    with Runner.open(ROM) as r:
        r.load_state(state)
        walk(r, ["right"] * 3 + ["up"] * 6 + ["right"] * 3)  # stairs -> downstairs
        downstairs = observe(r).nav.map_id
        mem = SpatialMemory()
        explore(r, mem, "down")
        doors = [c for c in observe(r).screen_map.doors() if c[1] == 7]
        assert doors  # the front door mats
        go_to(r, mem, doors[0])
        outside = observe(r).nav.map_id
        assert outside not in (BEDROOM, downstairs)
        own_door = (observe(r).nav.x, observe(r).nav.y - 1)
        steps = 0
        for d in ["right", "down", "left", "up"] * 2:
            smap = observe(r).screen_map
            others = [c for c in smap.doors() if c != own_door]
            if others:
                go_to(r, mem, others[0])
                break
            steps += explore(r, mem, d).steps
        assert observe(r).nav.map_id not in (BEDROOM, downstairs, outside)  # entered a different building
        assert steps <= 60


def test_go_to_a_remembered_off_screen_cell_follows_what_was_seen(tmp_path):
    from routes import MOM_TO_GRASS, TO_MOM, walk

    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "n.state")
        walk(r, TO_MOM + MOM_TO_GRASS[:10])  # outside the house, in town
        mem = SpatialMemory()
        assert go_to(r, mem, (10, 12)).reason == "arrived"  # look around the south of town
        assert go_to(r, mem, (5, 7)).reason == "arrived"  # and come back
        obs = observe(r)
        goal = (15, 14)
        assert goal not in obs.screen_map.cells and mem.map(0).seen[goal] == "."
        route = mem.seen_path(0, (obs.nav.x, obs.nav.y), goal, obs.screen_map.cells)
        res = go_to(r, mem, goal)
        assert res.reason == "arrived" and res.steps <= len(route) + 4  # people may make it wait or step round


def test_leaving_a_house_reports_the_cell_after_the_games_own_step_out(tmp_path):
    from pokemon_agent.controller import step
    from routes import MOM_TO_GRASS, TO_MOM, walk

    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "n.state")
        walk(r, TO_MOM + MOM_TO_GRASS[:10])  # outside the house, in town
        mem = SpatialMemory()
        assert go_to(r, mem, (13, 6)).reason == "arrived"  # below the rival's house door
        res = go_to(r, mem, (13, 5))  # the door: in we go
        assert res.reason == "scene_transition" and observe(r).nav.map_id == 39
        inside = observe(r).nav
        assert (inside.x, inside.y) == (2, 7)
        for _ in range(3):  # turn, then off the mat: back out
            res = step(r, "down", epoch=r.epoch)
            if "map_changed" in res.outcomes:
                break
        assert "map_changed" in res.outcomes
        assert (res.after.nav.map_id, res.after.nav.x, res.after.nav.y) == (0, 13, 6)  # not still on the door (13,5)
        r.wait(30)
        assert (observe(r).nav.x, observe(r).nav.y) == (13, 6)  # and nothing moves afterwards
