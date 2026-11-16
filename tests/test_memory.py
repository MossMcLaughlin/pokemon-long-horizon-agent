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
