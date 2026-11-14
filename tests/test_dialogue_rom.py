"""R06 (Mom) and R09 (Oak cutscene) for advance_one_page. Run with `uv run pytest -q -m rom`.

Routes here are test scripts built from step(); the agent never gets them.
"""

from pathlib import Path

import pytest

from pokemon_agent.controller import advance_one_page, step
from pokemon_agent.environment import observe
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.runner import Runner

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]

TO_MOM = ["right"] * 3 + ["up"] * 6 + ["right"] * 3 + ["down"] * 4 + ["left"] * 2
MOM_TO_GRASS = ["down"] * 4 + ["left"] * 4 + ["down"] * 2 + ["right"] * 6 + ["up"] * 7
MOM_LINES = ["MOM: Right.", "All boys leave", "home some day.", "It said so on TV.",
             "PROF.OAK, next", "door, is looking", "for you."]


def walk(r, route):
    res = None
    for d in route:
        res = step(r, d, epoch=r.epoch)
        if res.reason == "input_ignored":  # after a warp; see D-010
            res = step(r, d, epoch=r.epoch)
    return res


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
        start, results = r.frame_count, []
        quiet = 0
        while r.frame_count - start < 8000 and quiet < 300:
            obs = observe(r)
            if obs.mode == "dialogue":
                res = advance_one_page(r, epoch=r.epoch)
                results.append(res)
                assert res.termination == "completed", (res.reason, res.issues)
                quiet = 0
            else:
                assert obs.mode in ("overworld", "transition"), obs.mode
                before = (obs.nav.map_id, obs.nav.x, obs.nav.y)
                r.wait(10)
                after = observe(r).nav
                quiet = quiet + 10 if (after.map_id, after.x, after.y) == before else 0
        assert quiet >= 300, "cutscene still running at the frame budget"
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
