"""R06 (Mom) and R09 (Oak cutscene) for advance_one_page. Run with `uv run pytest -q -m rom`.

Routes here are test scripts built from step(); the agent never gets them.
"""

from pathlib import Path

import pytest

from pokemon_agent.controller import advance_one_page, step
from pokemon_agent.environment import observe
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.runner import Runner
from routes import MOM_TO_GRASS, TO_MOM, run_cutscene, walk

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]

MOM_LINES = ["MOM: Right.", "All boys leave", "home some day.", "It said so on TV.",
             "PROF.OAK, next", "door, is looking", "for you."]


def lines_in_order(pages):
    out = []
    for page in pages:
        for line in page.lines:
            if not out or out[-1] != line:  # a scrolled line reappears on the next page
                out.append(line)
    return out


@pytest.fixture(scope="module")
def states(tmp_path_factory):
    d = tmp_path_factory.mktemp("states")
    with Runner.open(ROM) as r:
        setup_newgame(r, d / "newgame.state")
        walk(r, TO_MOM)
        r.save_state(d / "mom.state")
        last = walk(r, MOM_TO_GRASS)
        assert last.reason == "dialogue_appeared"
        r.save_state(d / "oak.state")
    return d


def test_r06_mom_all_pages_in_order(states):
    with Runner.open(ROM) as r:
        r.load_state(states / "mom.state")
        r.press("a", hold_frames=2, release_frames=4, epoch=r.epoch)  # talk to Mom
        pages, results = [], []
        for _ in range(20):  # safety cap, not the expected page count
            res = advance_one_page(r, epoch=r.epoch)
            results.append(res)
            pages.extend(res.text_pages)
            if res.termination != "completed" or res.reason == "dialogue_closed":
                break
        assert results[-1].reason == "dialogue_closed" and results[-1].after.mode == "overworld"
        assert all(res.inputs == ("a",) for res in results)  # exactly one A per call
        assert lines_in_order(pages) == MOM_LINES
        assert not any(p.partial for p in pages)


def test_r09_oak_cutscene_completes_without_deadlock(states):
    with Runner.open(ROM) as r:
        r.load_state(states / "oak.state")
        start_map = observe(r).nav.map_id
        results, settled = run_cutscene(r)
        assert settled, "cutscene still running at the frame budget"
        assert all(res.termination == "completed" for res in results), [res.reason for res in results]
        end = observe(r)
        assert end.mode == "overworld" and end.nav.map_id != start_map
        assert len(results) >= 20 and not any(p.partial for res in results for p in res.text_pages)
        res = walk(r, ["down"])  # the player has control again: the game reacts to input
        assert res.termination in ("completed", "interrupted"), res.reason


def test_advance_rejected_outside_dialogue(states):
    with Runner.open(ROM) as r:
        r.load_state(states / "newgame.state")
        frames = r.frame_count
        res = advance_one_page(r, epoch=r.epoch)
        assert (res.termination, res.reason, res.inputs) == ("rejected", "precondition_mode_overworld", ())
        assert r.frame_count == frames
