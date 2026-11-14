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
