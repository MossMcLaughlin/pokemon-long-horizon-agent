"""R14 (M08): heal at a Pokémon Center through the agent's own options (talk to the nurse, answer her menu).

The state comes from an agent run (`checkpoints/20261115-204852-m11`, copied to fixtures/states/): SQUIRTLE 16/22
inside the Viridian City Pokémon Center. Run with `uv run pytest -q -m rom`.
"""

from pathlib import Path

import pytest

from pokemon_agent.environment import observe
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.options import execute, legal_options
from pokemon_agent.rom_profile import read_party
from pokemon_agent.runner import Runner

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "roms" / "pokemon_blue.gb"
STATE = ROOT / "fixtures" / "states" / "viridian_center.state"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not (ROM.exists() and STATE.exists()), reason="ROM or state missing")]


def test_r14_heal_at_a_pokemon_center():
    mem = SpatialMemory()
    with Runner.open(ROM) as r:
        r.load_state(STATE)
        (mon,) = read_party(r)
        assert mon.hp < mon.max_hp
        nurse = next(o for o in legal_options(observe(r), mem) if o.kind == "talk" and o.arg.startswith("nurse"))
        assert execute(r, nurse, observe(r).ref[0], mem).reason == "dialogue_appeared"
        answered = []
        for _ in range(40):
            o = observe(r)
            if o.mode == "overworld" and answered:
                break
            opts = legal_options(o, mem)
            pick = next((x for x in opts if x.kind == "select" and x.arg in ("HEAL", "YES")), None)
            if pick:
                answered.append(pick.arg)
            execute(r, pick or opts[0], o.ref[0], mem)  # otherwise advance / wait
        (mon,) = read_party(r)
        assert answered and mon.hp == mon.max_hp


LOW_HP = ROOT / "fixtures" / "states" / "route22_low_hp.state"  # from checkpoints/20261115-211551-end: SQUIRTLE 2/27


@pytest.mark.skipif(not LOW_HP.exists(), reason="state missing")
def test_r15_use_a_potion_from_the_start_menu():
    """R15 (M08): START -> ITEM -> POTION -> USE -> SQUIRTLE through the agent's options. The bag list partly covers
    the START menu's border; that screen is still a menu (it was "unknown", and a live run pressed buttons blindly)."""
    plan = ["press start", "select ITEM", "select POTION", "select USE", "select SQUIRTLE"]
    mem = SpatialMemory()
    with Runner.open(ROM) as r:
        r.load_state(LOW_HP)
        r.wait(60, epoch=r.epoch)
        assert read_party(r)[0].hp == 2
        for _ in range(30):
            if not plan:
                break
            o = observe(r)
            want = next((x for x in legal_options(o, mem) if x.label.startswith(plan[0])), None)
            if want is not None and execute(r, want, o.ref[0], mem).termination == "completed":
                plan.pop(0)
            else:
                r.wait(20, epoch=r.epoch)
        r.wait(120, epoch=r.epoch)
        assert not plan and read_party(r)[0].hp > 2
