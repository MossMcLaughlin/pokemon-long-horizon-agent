"""R07 (YES/NO) and R08 (naming keyboard). Run with `uv run pytest -q -m rom`."""

from pathlib import Path

import pytest

from pokemon_agent.controller import advance_one_page, select_visible_option
from pokemon_agent.environment import observe
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.runner import Runner
from routes import LAB_TO_CHARMANDER, MOM_TO_GRASS, TO_MOM, advance_until_not_dialogue, run_cutscene, walk, wait_mode

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
PARTY_COUNT = 0xD163  # test-only check of the outcome
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]


@pytest.fixture(scope="module")
def yes_no_state(tmp_path_factory):
    """Oak's 'So! You want the fire POKéMON, CHARMANDER?' with YES/NO not yet drawn."""
    path = tmp_path_factory.mktemp("st") / "starter_question.state"
    with Runner.open(ROM) as r:
        setup_newgame(r, path.with_name("newgame.state"))
        walk(r, TO_MOM + MOM_TO_GRASS)
        _, settled = run_cutscene(r)
        assert settled
        walk(r, LAB_TO_CHARMANDER)
        r.press("a", hold_frames=2, release_frames=1, epoch=r.epoch)
        for _ in range(4):  # dex page(s), fade back, then Oak's question
            wait_mode(r)
            advance_until_not_dialogue(r)
            if observe(r).mode == "choice":
                break
        assert observe(r).mode == "choice"
        r.save_state(path)
    return path


def test_r07_dialogue_helper_stops_at_yes_no(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        obs = observe(r)
        assert obs.mode == "choice" and obs.screen.menus[0].options == ("YES", "NO")
        frames = r.frame_count
        res = advance_one_page(r, epoch=r.epoch)  # must not confirm anything
        assert (res.termination, res.reason, res.inputs) == ("rejected", "precondition_mode_choice", ())
        assert r.frame_count == frames


def test_r07_no_is_confirmed_only_with_cursor_on_no(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        res = select_visible_option(r, "NO", epoch=r.epoch)
        assert (res.termination, res.reason, res.inputs) == ("completed", "option_confirmed", ("down", "a"))
        advance_until_not_dialogue(r)
        assert observe(r).mode == "overworld" and r.read_bytes(PARTY_COUNT)[0] == 0


def test_r07_yes_takes_starter_then_stops_at_nickname_prompt(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        res = select_visible_option(r, "YES", epoch=r.epoch)
        assert (res.reason, res.inputs) == ("option_confirmed", ("a",))
        results = advance_until_not_dialogue(r)
        assert results[-1].reason == "choice_appeared" and results[-1].choice.options == ("YES", "NO")
        assert r.read_bytes(PARTY_COUNT)[0] == 1


def test_select_rejects_label_not_visible(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        res = select_visible_option(r, "MAYBE", epoch=r.epoch)
        assert (res.termination, res.reason, res.inputs) == ("rejected", "label_not_visible", ())


def test_r08_naming_keyboard_is_naming_not_dialogue(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        select_visible_option(r, "YES", epoch=r.epoch)
        advance_until_not_dialogue(r)
        res = select_visible_option(r, "YES", epoch=r.epoch)  # yes, give a nickname
        assert res.reason == "option_confirmed"
        obs = wait_mode(r, leave=("dialogue", "choice", "transition", "unknown"))
        assert obs.mode == "naming"
        frames = r.frame_count
        assert advance_one_page(r, epoch=r.epoch).reason == "precondition_mode_naming"
        assert select_visible_option(r, "A", epoch=r.epoch).reason == "precondition_mode_naming"
        assert r.frame_count == frames
