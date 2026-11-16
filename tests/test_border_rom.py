"""R16: exploring along a map's edge does not cross into the next map sideways.

Run 20261115-225724 ping-ponged between Viridian City (map 1) and Route 1 (map 12): at (21,35), Viridian's bottom
row, "explore left" took its first step down across the known exit into Route 1, and the next "explore up" came
back. The bundle is the run's end checkpoint (copied to fixtures/states/viridian_border/), whose memory knows the
exit (21,35) down -> map 12. Run with `uv run pytest -q -m rom`.
"""

from pathlib import Path

import pytest

from pokemon_agent import checkpoint
from pokemon_agent.environment import observe
from pokemon_agent.navigation import explore, go_to
from pokemon_agent.runner import Runner
from pokemon_agent.state import AgentState

ROOT = Path(__file__).resolve().parent.parent
ROM = ROOT / "roms" / "pokemon_blue.gb"
BUNDLE = ROOT / "fixtures" / "states" / "viridian_border"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not (ROM.exists() and BUNDLE.exists()), reason="ROM or state missing")]


def test_r16_explore_stays_on_the_map_at_its_edge():
    with Runner.open(ROM) as r:
        agent, _, _ = checkpoint.load(BUNDLE, r)
        st = AgentState.from_dict(agent)
        r.wait(60, epoch=r.epoch)
        assert go_to(r, st.memory, (21, 35)).reason == "arrived"
        res = explore(r, st.memory, "left")
        nav = observe(r).nav
        assert res.reason == "next_step_leaves_the_map" and nav.map_id == 1
