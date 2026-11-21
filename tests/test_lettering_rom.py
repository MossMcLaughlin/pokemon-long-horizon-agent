"""D-110: the words painted beside Pokémon Center and Poké Mart doors ("POKé", "MART") name those doors.

`pewter_arrival` is RUN011's Pewter City checkpoint (checkpoints/20261121-173019-b-town_pewter_city), at the city's
south edge. Everything here is button presses and reads. Run with `uv run pytest -q -m rom`.
"""

from pathlib import Path

import pytest

from pokemon_agent.environment import observe
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.navigation import go_to
from pokemon_agent.prompt import sections
from pokemon_agent.runner import Runner
from pokemon_agent.state import AgentState

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "roms" / "pokemon_blue.gb"
STATE = ROOT / "fixtures" / "states" / "pewter_arrival.state"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not (ROM.exists() and STATE.exists()), reason="ROM or state missing")]


def test_center_and_mart_doors_are_named_by_the_words_beside_them():
    st = AgentState()
    with Runner.open(ROM) as r:
        r.load_state(STATE)
        assert go_to(r, st.memory, (16, 27)).reason == "arrived"
        o = observe(r)
        assert o.screen_map.labels == {(13, 25): "POKé"}
        text = "\n".join(t for _, t in sections(o, st, "plan"))
        assert '(13,25) not used yet; "POKé" painted by the door (a Pokémon Center)' in text
        assert go_to(r, st.memory, (16, 18)).reason == "arrived"
        o = observe(r)
        assert (16, 17) in o.screen_map.doors() and (16, 17) not in o.screen_map.labels  # the Gym: no word
        assert go_to(r, st.memory, (22, 19)).reason == "arrived"
        assert observe(r).screen_map.labels == {(23, 17): "MART"}
    m = SpatialMemory.from_dict(st.memory.to_dict()).map(2)  # remembered off screen, and in checkpoints
    assert m.labels == {(13, 25): "POKé", (23, 17): "MART"}
    assert st.memory.sketch(2, (22, 19)).endswith('(13,25) "POKé" (a Pokémon Center); (23,17) "MART" (a Poké Mart)')
