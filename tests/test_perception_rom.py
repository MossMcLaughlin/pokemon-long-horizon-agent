"""A12 perception: Town Map location names, nearby places, people's appearance; the talk skill."""

from pathlib import Path

import pytest

from pokemon_agent import navigation
from pokemon_agent.environment import observe
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.planner import nearby_places
from pokemon_agent.rom_profile import location
from pokemon_agent.runner import Runner
from routes import MOM_TO_GRASS, TO_MOM, run_cutscene, walk

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]


def test_town_map_names_outdoor_and_indoor_maps():
    assert location(ROM, 0).name == "PALLET TOWN" and location(ROM, 12).name == "ROUTE 1"
    assert location(ROM, 37).name == location(ROM, 40).name == "PALLET TOWN"  # house, lab
    assert location(ROM, 0x29).name == "VIRIDIAN CITY"  # its Pokémon Center
    near = nearby_places(ROM, location(ROM, 0))
    assert near.startswith("Town Map around PALLET TOWN") and "ROUTE 1 (1 north)" in near
    assert "VIRIDIAN CITY (3 north)" in near


def test_mom_is_labelled_and_talk_to_opens_her_text(tmp_path):
    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "n.state")
        walk(r, TO_MOM[:-2])
        obs = observe(r)
        assert obs.place_text.startswith("PALLET TOWN (indoors")
        mom = [c for c, look in obs.screen_map.looks.items() if look.startswith("MOM")]
        assert len(mom) == 1
        res = navigation.talk_to(r, SpatialMemory(), mom[0])
        assert (res.status, res.reason) == ("completed", "dialogue_appeared")
        assert observe(r).mode == "dialogue"


def test_lab_people_have_their_appearance(tmp_path):
    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "n.state")
        walk(r, TO_MOM + MOM_TO_GRASS)
        _, settled = run_cutscene(r)
        assert settled
        looks = observe(r).screen_map.looks.values()
        assert any(v.startswith("PROF.OAK") for v in looks) and any(v.startswith("rival") for v in looks)
        assert sum(v.startswith("item ball") for v in looks) == 3  # the three starters on the table


def test_signs_are_marked_and_talk_to_reads_one(tmp_path):
    from pokemon_agent.controller import advance_one_page

    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "n.state")
        walk(r, TO_MOM + MOM_TO_GRASS[:10])  # outside the house, in town
        smap = observe(r).screen_map
        assert (7, 9) in smap.signs() and smap.cells[(7, 9)] == "S"  # the town sign, in view
        res = navigation.talk_to(r, SpatialMemory(), (7, 9))
        assert (res.status, res.reason) == ("completed", "dialogue_appeared")
        page = advance_one_page(r, epoch=r.epoch)
        assert "PALLET TOWN" in " ".join(" ".join(p.lines) for p in page.text_pages)
