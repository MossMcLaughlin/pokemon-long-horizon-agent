"""D-103: water, small trees and ledges on the Screen grid; ledge jumps, SURF and CUT through the agent's own options.

States come from agent runs (copied to fixtures/states/): `viridian_ledge` (checkpoints/20261115-214519-m25, outside
the Viridian Pokémon Center above the ledge row), `route2_cut_tree` (checkpoints/20261118-095117-end, Route 2 next to
the small tree), `mt_moon` (checkpoints/20261118-102215-b-level_20, Mt. Moon 1F next to a raised floor), `pallet_shore` (RUN011's Pokédex checkpoint, walked out of the lab to Pallet's south shore). SURF and
CUT need the move and a badge: those two are TEST FIXTURE RAM writes; everything after is button presses.
Run with `uv run pytest -q -m rom`.
"""

from pathlib import Path

import pytest

from pokemon_agent.environment import observe
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.navigation import go_to
from pokemon_agent.options import execute, legal_options, resolve
from pokemon_agent.rom_profile import PARTY_MONS, read_party
from pokemon_agent.runner import Runner

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "roms" / "pokemon_blue.gb"
STATES = ROOT / "fixtures" / "states"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM missing")]
BADGES = 0xD356  # wObtainedBadges (TEST FIXTURE write only)
MOVE_IDS = {"SURF": 0x39, "CUT": 0x0F}


def _state(name):
    path = STATES / name
    if not path.exists():
        pytest.skip(f"{name} missing")
    return path


def _teach(r, move, badge_bit):
    """TEST FIXTURE: the first party Pokémon knows `move` (slot 2, 15 PP) and the badge that allows it is owned."""
    r.fixture_write(PARTY_MONS + 9, bytes([MOVE_IDS[move]]))
    r.fixture_write(PARTY_MONS + 0x1D + 1, bytes([15]))
    r.fixture_write(BADGES, bytes([1 << badge_bit]))


def _use_field_move(r, mem, move):
    """START > POKéMON > first Pokémon > move, by the options' labels; then whatever text follows."""
    plan = ["press start", "select POKéMON", f"select {read_party(r)[0].name}", f"select {move}"]
    for _ in range(30):
        o = observe(r)
        if o.mode == "overworld" and not plan:
            return
        opts = legal_options(o, mem)
        want = next((x for x in opts if plan and x.label.startswith(plan[0])), None) or next(
            (x for x in opts if x.kind in ("advance", "wait")), None)
        if want is None:
            r.wait(10, epoch=r.epoch)
            continue
        if execute(r, want, o.ref[0], mem).termination == "completed" and plan and want.label.startswith(plan[0]):
            plan.pop(0)
    raise AssertionError(f"field move not finished: {plan}")


def test_a_ledge_is_marked_and_jumped_one_way():
    mem = SpatialMemory()
    with Runner.open(ROM) as r:
        r.load_state(_state("viridian_ledge.state"))
        o = observe(r)
        assert (o.nav.map_id, o.nav.x, o.nav.y) == (1, 23, 26)
        assert all(o.screen_map.cells[(x, 27)] == "v" for x in range(20, 29))  # the ledge row under the center
        assert o.screen_map.path((23, 28)) == ["down"]  # one move: the jump
        res = go_to(r, mem, (23, 29))
        o = observe(r)
        assert (res.status, (o.nav.x, o.nav.y)) == ("completed", (23, 29))
        assert any("jumped_ledge" in a.outcomes for a in res.actions)
        m = mem.map(1)
        assert m.edges[(23, 26, "down")] == (23, 28)  # one move from above the ledge to below it
        assert mem.path(1, (23, 28), (23, 26)) is None  # and not back up
        assert o.screen_map.path((23, 26)) != ["up", "up", "up"]  # the screen route goes round, not up the ledge


def test_a_small_tree_is_marked_faced_and_cut():
    mem = SpatialMemory()
    with Runner.open(ROM, fixture=True) as r:
        r.load_state(_state("route2_cut_tree.state"))
        o = observe(r)
        assert o.screen_map.cells[(5, 10)] == "T"
        assert not any(ch in "v<>" for ch in o.screen_map.cells.values())  # the gate house's wall is no ledge
        assert not any(x.kind == "face" for x in legal_options(o, mem))  # nobody knows CUT yet
        _teach(r, "CUT", 1)  # CASCADEBADGE
        o = observe(r)
        face = next(x for x in legal_options(o, mem) if x.kind == "face")
        assert (face.arg, face.target) == ("tree", (5, 10))
        assert resolve("ANSWER: GO 5 10", legal_options(o, mem), o, mem)[0] == face  # GO onto it means facing it
        assert execute(r, face, o.ref[0], mem).reason == "facing_target"
        _use_field_move(r, mem, "CUT")
        r.wait(60, epoch=r.epoch)
        assert observe(r).screen_map.cells[(5, 10)] == "."


def test_water_is_marked_and_crossed_with_surf():
    mem = SpatialMemory()
    with Runner.open(ROM, fixture=True) as r:
        r.load_state(_state("pallet_shore.state"))
        o = observe(r)
        assert all(o.screen_map.cells[(x, 14)] == "~" for x in range(4, 8)) and not o.screen_map.surfing
        assert go_to(r, mem, (5, 15)).reason == "unreachable"  # not walkable without SURF
        _teach(r, "SURF", 4)  # SOULBADGE
        o = observe(r)
        face, _ = resolve("ANSWER: GO 6 16", legal_options(o, mem), o, mem)  # far out: the shore cell nearest it
        assert face.kind == "face" and face.arg == "water"
        assert execute(r, face, o.ref[0], mem).reason == "facing_target"
        _use_field_move(r, mem, "SURF")
        assert go_to(r, mem, (6, 16)).reason == "arrived" and observe(r).screen_map.surfing
        assert go_to(r, mem, (8, 15)).reason == "arrived"  # back onto land: off the water
        o = observe(r)
        assert (o.nav.x, o.nav.y) == (8, 15) and not o.screen_map.surfing


def test_a_raised_cave_floor_edge_is_a_wall_routes_go_round():
    """TEST-FREE3 bumped into a raised floor in Mt. Moon for 3 hours (D-090): both cells are walkable tiles, but the
    game refuses a step between that tile pair (TilePairCollisionsLand)."""
    mem = SpatialMemory()
    with Runner.open(ROM) as r:
        r.load_state(_state("mt_moon.state"))
        for _ in range(60):
            o = observe(r)
            if o.mode == "overworld":
                break
            execute(r, legal_options(o, mem)[0], o.ref[0], mem)  # the trainer's last pages
        assert (o.nav.map_id, o.nav.x, o.nav.y) == (59, 7, 24)
        assert {(9, 22, "right"), (10, 22, "left")} <= o.screen_map.walls
        assert o.screen_map.cells[(9, 22)] == o.screen_map.cells[(10, 22)] == "."  # both look walkable
        route = o.screen_map.path((10, 22))
        assert route is not None and route[-1] != "right"  # not across the edge from (9, 22)
        assert go_to(r, mem, (10, 22)).reason == "arrived" and (10, 22, "left") in mem.map(59).walls
