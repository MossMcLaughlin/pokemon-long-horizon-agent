"""D-108: a step the game ignored right after a battle is not a wall; a move marked blocked is still tried when it is
the only way. States from RUN011 session 4's start (checkpoints/20261120-151449-end, Viridian Forest), copied to
fixtures/states/: `forest_after_battle` (the overworld just back from a wild battle at (16,12), facing down: the game
ignores input ~14 more frames), `forest_strip` ((1,19) in the 2-wide strip to the forest's north exit).
Run with `uv run pytest -q -m rom`."""

from pathlib import Path

import pytest

from pokemon_agent.environment import observe
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.navigation import go_to
from pokemon_agent.options import Option, execute
from pokemon_agent.runner import Runner

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "roms" / "pokemon_blue.gb"
STATES = ROOT / "fixtures" / "states"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM missing")]


def _state(name):
    path = STATES / name
    if not path.exists():
        pytest.skip(f"{name} missing")
    return path


def test_the_first_step_after_a_battle_is_not_counted_as_a_wall():
    mem = SpatialMemory()
    with Runner.open(ROM) as r:
        r.load_state(_state("forest_after_battle.state"))
        res = execute(r, Option("step", "down"), r.epoch, mem)  # the picker's one step: was a bump, counted
        o = observe(r)
        assert (res.reason, (o.nav.x, o.nav.y)) == ("position_changed", (16, 13)) and not mem.map(51).blocked
        r.load_state(_state("forest_after_battle.state"))
        res = go_to(r, mem, (16, 14))
        assert res.reason == "arrived" and res.actions[0].reason == "no_progress"  # the ignored first tap
        assert not mem.map(51).blocked


def test_a_move_marked_blocked_is_tried_when_it_is_the_only_way():
    mem = SpatialMemory()
    with Runner.open(ROM) as r:
        r.load_state(_state("forest_strip.state"))
        mem.note_position(observe(r).nav, observe(r).screen_map)
        m = mem.map(51)
        m.seen.update({(x, y): "#" for x in range(3, 6) for y in range(8, 15)})  # the trees above, as RUN011 saw them
        m.blocked[(1, 18, "up")] = m.blocked[(2, 19, "up")] = 2  # RUN011's marks (the boy stands at (2,18))
        res = go_to(r, mem, (1, 15))
        assert res.reason == "arrived" and (1, 18, "up") not in m.blocked
