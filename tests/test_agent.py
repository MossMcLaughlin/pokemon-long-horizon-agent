from pokemon_agent.agent import Option, legal_options, parse_choice
from pokemon_agent.environment import Observation
from pokemon_agent.rom_profile import Nav
from pokemon_agent.screen import decode


def test_parse_choice():
    assert parse_choice("2", 3) == 1 and parse_choice(" 3. ", 3) == 2
    assert parse_choice("Go down to find the door at x 3.\nANSWER: 3", 3) == 2
    assert parse_choice("answer: 1", 3) == 0
    assert parse_choice("I pick 3 at x 5", 3) is None  # numbers in prose are not answers
    assert parse_choice("ANSWER: 4", 3) is None and parse_choice("none", 3) is None and parse_choice("", 3) is None


def test_overworld_options():
    obs = Observation((0, 0), 0, "overworld", Nav("current", 1, 2, 3, "up", "none"), decode(bytes([0x10] * 360)))
    labels = [o.label for o in legal_options(obs)]
    assert labels == ["step up", "step down", "step left", "step right", "press a", "press start"]


def test_dialogue_has_single_option():
    obs = Observation((0, 0), 0, "dialogue", Nav("current"), None)
    assert legal_options(obs) == [Option("advance")]


def test_choose_attaches_screenshot_when_role_has_vision(tmp_path):
    import numpy as np

    from pokemon_agent.agent import choose
    from pokemon_agent.models import Models
    from pokemon_agent.runlog import RunLog

    sent = []

    class T:
        def post(self, url, headers, body, timeout):
            sent.append(body)
            return 200, {}, {"choices": [{"message": {"content": "Explore first.\nANSWER: 2"}}], "usage": {}}

    cfg = {"budget": {}, "providers": {"p": {"base_url": "http://x", "api_key_env": ""}},
           "roles": {"choose": {"provider": "p", "model": "m:free", "vision": True}}}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 1, 2, 3, "up", "none"), decode(bytes([0x10] * 360)))
    opts = legal_options(obs)
    idx, _ = choose(Models(cfg, transport=T()), RunLog(tmp_path, {}, run_id="r"), obs, opts, [],
                 frame=np.zeros((144, 160, 4), np.uint8))
    content = sent[0]["messages"][1]["content"]
    assert idx == 1 and content[0]["type"] == "text" and content[1]["image_url"]["url"].startswith("data:image/png")


def test_exits_are_counted_per_map_not_per_cell():
    from pokemon_agent.agent import Option, _pick_key
    warp = Option("warp", target=(6, 1, "right", 38))
    assert _pick_key(("overworld", 37, 7, 1), warp) == _pick_key(("overworld", 37, 5, 3), warp)
    step = Option("step", "up")
    assert _pick_key(("overworld", 37, 7, 1), step) != _pick_key(("overworld", 37, 5, 3), step)
