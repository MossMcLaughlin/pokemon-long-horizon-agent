"""ROM-free spatial memory tests with synthetic step results."""

from types import SimpleNamespace as NS

from pokemon_agent.memory import SpatialMemory
from pokemon_agent.rom_profile import Nav


def res(before, after, reason):
    nav = lambda m, x, y: NS(nav=Nav("current", m, x, y, "up", "none"))  # noqa: E731
    return NS(before=nav(*before), after=nav(*after), reason=reason)


def walk_line(mem):
    mem.record_step("right", res((1, 0, 0), (1, 1, 0), "position_changed"))
    mem.record_step("right", res((1, 1, 0), (1, 2, 0), "position_changed"))


def test_confirmed_moves_are_walkable_both_ways():
    mem = SpatialMemory()
    walk_line(mem)
    assert mem.path(1, (0, 0), (2, 0)) == ["right", "right"]
    assert mem.path(1, (2, 0), (0, 0)) == ["left", "left"]


def test_ledge_jump_is_one_way():
    mem = SpatialMemory()
    mem.record_step("down", res((1, 0, 0), (1, 0, 2), "position_changed"))
    assert mem.path(1, (0, 0), (0, 2)) == ["down"]
    assert mem.path(1, (0, 2), (0, 0)) is None


def test_blockage_is_counted_not_permanent():
    mem = SpatialMemory()
    walk_line(mem)
    mem.record_step("right", res((1, 1, 0), (1, 1, 0), "no_progress"))
    assert mem.map(1).blocked[(1, 0, "right")] == 1  # e.g. an NPC stood there once
    assert mem.path(1, (0, 0), (2, 0)) == ["right", "right"]  # one failure: still usable
    mem.record_step("right", res((1, 1, 0), (1, 1, 0), "no_progress"))
    assert mem.path(1, (0, 0), (2, 0)) is None  # avoided after repeated failures...
    mem.record_step("right", res((1, 1, 0), (1, 2, 0), "position_changed"))
    assert mem.path(1, (0, 0), (2, 0)) == ["right", "right"]  # ...until it works again
    mem.record_step("up", res((1, 0, 0), (1, 0, 0), "no_progress"))
    assert mem.map(1).tried(0, 0, "up")


def test_turn_and_ignored_inputs_teach_nothing():
    mem = SpatialMemory()
    for reason in ("turn_only", "input_ignored"):
        mem.record_step("up", res((1, 0, 0), (1, 0, 0), reason))
    assert not mem.map(1).blocked and not mem.map(1).edges


def test_warp_recorded_one_way():
    mem = SpatialMemory()
    mem.record_step("right", res((1, 6, 1), (2, 7, 1), "scene_transition"))
    assert mem.map(1).warps == {(6, 1, "right"): (2, 7, 1)}
    assert (7, 1) in mem.map(2).visited and not mem.map(2).warps


def test_leads_and_frontier():
    mem = SpatialMemory()
    walk_line(mem)
    leads = mem.leads(1, (0, 0))
    assert all(ld.direction != "right" or ld.cell == (2, 0) for ld in leads)
    assert mem.frontier(1, (0, 0), "right").cell == (2, 0)
    assert mem.frontier(1, (0, 0), "left").cell == (0, 0)


def test_ascii_and_round_trip():
    mem = SpatialMemory()
    walk_line(mem)
    mem.record_step("up", res((1, 2, 0), (1, 2, 0), "no_progress"))
    mem.record_step("down", res((1, 0, 0), (2, 5, 5), "scene_transition"))
    text = mem.ascii(1, (1, 0))
    assert text.splitlines()[1] == "W@?"  # open leads show before a failed direction
    again = SpatialMemory.from_dict(mem.to_dict())
    assert again.to_dict() == mem.to_dict()


def test_arrivals_survive_round_trip():
    from pokemon_agent.memory import SpatialMemory
    mem = SpatialMemory()
    mem.map(38).arrivals = 3
    assert SpatialMemory.from_dict(mem.to_dict()).map(38).arrivals == 3


def test_seen_cells_route_sketch_and_round_trip():
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.screen_map import ScreenMap

    m = SpatialMemory()
    # a corridor seen earlier: (0,0)..(4,0) walkable, a wall below, a door at the far end
    m.note_screen(1, ScreenMap(0, 0, {(x, 0): "." for x in range(5)} | {(x, 1): "#" for x in range(5)} | {(5, 0): "D"}))
    m.note_screen(1, ScreenMap(0, 0, {(1, 0): "P"}))  # a person stood there: still walkable in memory
    assert m.seen_path(1, (0, 0), (5, 0)) == ["right"] * 5
    assert m.seen_path(1, (0, 0), (5, 0), live={(2, 0): "P"}) is None  # on screen, people block
    assert m.sketch(1, (0, 0)).splitlines()[1:] == ["y   0 @....D", "y   1 #####?"]
    assert SpatialMemory.from_dict(m.to_dict()).map(1).seen == m.map(1).seen


def test_planner_is_told_when_its_plan_reached_nothing():
    from pokemon_agent import planner
    from pokemon_agent.state import AgentState

    s = AgentState()
    s.memory.map(0).visited |= {(0, 0), (0, 1)}
    s.plan, s.plan_mark = "PLAN: go north", planner.progress_mark(s)
    s.decisions = 8
    assert "8 decisions ago" in planner.progress_since(s) and "not working" in planner.progress_since(s)
    s.memory.map(12).visited.add((5, 5))
    text = planner.progress_since(s)
    assert "1 new cells walked" in text and "new maps entered: 12" in text and "not working" not in text


def test_unused_doors_are_doors_seen_but_never_entered():
    from pokemon_agent.memory import SpatialMemory
    mem = SpatialMemory()
    town, house = mem.map(0), mem.map(37)
    town.seen.update({(5, 5): "D", (13, 5): "D", (5, 6): ".", (-1, 3): "D"})
    house.seen.update({(2, 7): "D", (3, 7): "D", (7, 1): "D"})
    house.warps[(2, 7, "down")] = (0, 5, 6)  # stood on the mat at (2,7) and stepped down: landed at (5,6) in town
    assert mem.unused_doors(0) == [(13, 5)]  # (5,5) is the door we came out of
    assert mem.unused_doors(37) == [(7, 1)]  # (3,7) is the other half of the mat


def test_crossing_an_edge_teaches_where_both_maps_end():
    """RUN002: Route 1's cells past its bottom edge (Pallet Town on screen) were kept as Route 1 and "explored"."""
    mem = SpatialMemory()
    route = mem.map(12)
    route.seen.update({(10, y): "." for y in range(30, 40)})  # the screen showed Pallet's top rows below Route 1
    mem.record_step("down", res((12, 10, 35), (0, 10, 0), "map_changed"))  # down from Route 1's last row
    assert route.limits == {"down": 35} and max(y for _, y in route.seen) == 36  # one row past it is kept
    mem.record_step("up", res((0, 10, 0), (12, 10, 35), "map_changed"))  # and back up from Pallet's row 0
    assert route.limits == {"down": 35}
    route.visited.add((10, 34))
    assert route.ways_off()["down"] == [(10, 36)] and route.inside((10, 35)) and not route.inside((10, 36))


def test_an_edge_crossed_one_way_is_a_known_exit_both_ways():
    """RUN006 (20261116-085942): with the parcel, the agent stood at Route 1 (12,30) for ~100 decisions without
    knowing the south edge leads to Pallet Town: it had only crossed it going north, so only Pallet's side knew."""
    mem = SpatialMemory()
    mem.record_step("up", res((0, 10, 0), (12, 10, 35), "map_changed"))  # Pallet's top row up onto Route 1
    assert mem.map(12).warps == {(10, 35, "down"): (0, 10, 0)} and mem.map(0).warps == {(10, 0, "up"): (12, 10, 35)}
    mem.record_step("right", res((40, 3, 4), (41, 4, 4), "map_changed"))  # a door or stairs: no way back assumed
    assert mem.map(41).warps == {}


def test_unexplored_ground_is_summarised_in_blocks():
    from pokemon_agent.memory import MapMemory
    m = MapMemory()
    m.seen.update({(x, y): "." for x in range(0, 20) for y in range(0, 6)})  # a strip; everything around unseen
    blocks = m.unexplored()
    assert blocks and all(x1 - x0 <= 7 and y1 - y0 <= 7 for x0, y0, x1, y1 in blocks)
    m.seen.update({(x, y): "#" for x in range(-1, 21) for y in (-1, 6)} | {(x, y): "#" for x in (-1, 20) for y in range(6)})
    assert m.unexplored() == [] and m.fully_seen()


def test_checkpoints_from_before_mirroring_get_the_way_back_on_load():
    mem = SpatialMemory()
    mem.map(0).warps[(10, 0, "up")] = (12, 10, 35)  # Pallet -> Route 1, learned one way only
    mem.map(0).warps[(13, 6, "up")] = (39, 2, 7)  # a door: not mirrored
    loaded = SpatialMemory.from_dict(mem.to_dict())
    assert loaded.map(12).warps == {(10, 35, "down"): (0, 10, 0)} and loaded.map(39).warps == {}


def test_targets_with_no_way_found_are_remembered_and_cleared_on_a_new_visit():
    """RUN008 session 8: "go to x 25, y 23 (off screen: unseen ground)" was picked five times in Viridian Forest
    and never reached; the unreached count stops the offer after two failures (options.UNREACHED_LIMIT)."""
    mem = SpatialMemory()
    mem.map(51).unreached[(25, 23)] += 2
    assert SpatialMemory.from_dict(mem.to_dict()).map(51).unreached == {(25, 23): 2}
    mem.record_step("up", res((47, 5, 0), (51, 4, 47), "map_changed"))  # walked into the forest again
    assert not mem.map(51).unreached


def test_explore_goes_around_a_step_that_keeps_failing_and_always_ends(monkeypatch):
    """TEST-FREE3, Mt. Moon: up from (13,22) looked walkable on screen (a raised floor) but every step bumped;
    explore counted no step per bump and pressed up for 3 hours."""
    from pokemon_agent import navigation
    from pokemon_agent.screen_map import ScreenMap

    pos = [2, 4]
    wall = {(2, 4, "up")}  # open on screen, never passable
    cells = {(x, y): "." for x in range(5) for y in range(5)}

    def obs():
        return NS(mode="overworld", nav=Nav("current", 1, pos[0], pos[1], "up", "none"),
                  screen_map=ScreenMap(pos[0], pos[1], dict(cells)))

    def step(runner, d, epoch):
        before = obs()
        if (*pos, d) not in wall:
            dx, dy = navigation.DELTAS[d]
            pos[0], pos[1] = pos[0] + dx, pos[1] + dy
        after = obs()
        moved = (before.nav.x, before.nav.y) != (after.nav.x, after.nav.y)
        return NS(termination="completed" if moved else "no_progress",
                  reason="position_changed" if moved else "no_progress", outcomes=(), before=before, after=after)

    monkeypatch.setattr(navigation, "observe", lambda r: obs())
    monkeypatch.setattr(navigation.controller, "step", step)
    mem = SpatialMemory()
    res = navigation.explore(NS(epoch=0), mem, "up")
    assert res.steps >= 4 and pos[1] == 0  # bumped twice, then went round the failing step
    assert mem.map(1).avoided() == {(2, 4, "up")}

    wall |= {(x, y, d) for x in range(5) for y in range(5) for d in navigation.DELTAS}  # nothing moves at all
    cells = {(x, y): "." for x in range(5) for y in range(5)} | {(2, -1): "."}
    mem2 = SpatialMemory()
    res = navigation.explore(NS(epoch=0), mem2, "up")
    assert (res.status, res.steps) == ("blocked", 0) and len(res.actions) <= 2 * 2 * navigation.EXPLORE_STEPS * 3


def _tiles(grid: dict, fill: int = 0x00) -> bytes:
    """A 20x18 tile buffer whose cell (dx, dy) around the player (bottom-left tile) is `grid[(dx, dy)]`."""
    t = bytearray([fill] * 360)
    for (dx, dy), tile in grid.items():
        t[(9 + 2 * dy) * 20 + 8 + 2 * dx] = tile
    return bytes(t)


def test_terrain_cells_ledges_surfing_and_walls_from_tiles():
    """D-103: water / tree / ledge / tile-pair walls are told apart by tile ids, as the game does."""
    from pokemon_agent.rom_profile import Terrain
    from pokemon_agent.screen_map import build
    t = Terrain(water=frozenset({0x14}), trees=frozenset({0x3D}), ledges=((0x2C, 0x37, "down"),),
                edges=frozenset({(0x01, 0x05), (0x05, 0x01)}))
    grid = {(1, 0): 0x14, (-1, 0): 0x3D, (0, 1): 0x37, (0, 2): 0x01, (2, 1): 0x37, (3, 0): 0x05}
    grid |= {(0, 0): 0x2C, (2, 0): 0x01}  # stood-on tiles above the two "ledge" tiles: only 0x2C jumps
    smap = build(_tiles(grid, 0x01), {0x01, 0x05, 0x2C}, [], [], 10, 10, terrain=t)
    assert [smap.cells[(10 + dx, 10 + dy)] for dx, dy in [(1, 0), (-1, 0), (0, 1), (2, 1)]] == ["~", "T", "v", "#"]
    assert smap.path((10, 12)) == ["down"]  # the jump: one move, two cells
    assert (12, 10, "right") in smap.walls and (13, 10, "left") in smap.walls and not smap.surfing
    assert smap.furthest("left") is None or smap.furthest("left")[0] != "down"  # exploring sideways never jumps
    surfing = build(_tiles(grid | {(0, 0): 0x14}, 0x01), {0x01, 0x05, 0x2C}, [], [], 10, 10, terrain=t)
    assert surfing.surfing and surfing.path((11, 10)) == ["right"]


def test_routes_jump_ledges_one_way_cross_water_only_surfing_and_respect_walls():
    mem = SpatialMemory()
    m = mem.map(1)
    m.seen = {(x, y): "#" for x in range(5) for y in range(5)}  # a closed box: no route through unseen ground
    m.seen |= {(0, 0): ".", (0, 1): "v", (0, 2): ".", (1, 0): "~", (2, 0): ".", (1, 2): ".", (2, 2): "."}
    assert mem.route(1, (0, 0), (0, 2)) == ["down"]
    assert mem.route(1, (0, 2), (0, 0)) is None  # not back up the ledge
    assert mem.route(1, (0, 0), (2, 0)) is None and mem.route(1, (0, 0), (2, 0), surfing=True) == ["right", "right"]
    m.walls.add((0, 2, "right"))
    assert mem.route(1, (0, 2), (2, 2)) is None
    assert SpatialMemory.from_dict(mem.to_dict()).map(1).walls == {(0, 2, "right")}


def test_the_screen_legend_names_special_ground_and_raised_edges():
    from pokemon_agent.prompt import _terrain_legend
    from pokemon_agent.screen_map import ScreenMap
    cells = {(0, 0): ".", (1, 0): "~", (0, 1): "v", (2, 0): ".", (3, 0): "."}
    text = _terrain_legend(ScreenMap(0, 0, cells, walls=frozenset({(2, 0, "right"), (3, 0, "left")})))
    assert "~ water (not walkable; SURF crosses it)" in text and "v ledge" in text and "T small tree" not in text
    assert text.endswith("(an edge of raised ground): (2,0)-(3,0).")
    assert "you are surfing" in _terrain_legend(ScreenMap(1, 0, cells, surfing=True))


def test_a_blackout_on_foot_is_not_an_exit():
    """RUN011 #7745: poison fainted the last Pokémon in Mt. Moon; the next step landed in Viridian (D-113)."""
    from pokemon_agent.rom_profile import PartyMon
    mem = SpatialMemory()
    step = res((61, 14, 32), (1, 23, 26), "scene_transition")
    step.before.party = (PartyMon("WARTORTLE", 22, 0, 78, "OK", ()), PartyMon("", 0, 0, 0, "OK", ()))
    mem.record_step("left", step)
    assert not mem.map(61).warps and (23, 26) in mem.map(1).visited
    step.before.party = (PartyMon("WARTORTLE", 22, 3, 78, "PSN", ()),)
    mem.record_step("left", step)
    assert mem.map(61).warps == {(14, 32, "left"): (1, 23, 26)}
