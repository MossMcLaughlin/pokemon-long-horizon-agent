from pokemon_agent.agent import Option, legal_options, parse_choice
from pokemon_agent.environment import Observation
from pokemon_agent.rom_profile import Nav
from pokemon_agent.screen import decode


def test_parse_choice():
    assert parse_choice("2", 3) == 1
    assert parse_choice("I pick 3.", 3) == 2
    assert parse_choice("4", 3) is None and parse_choice("none", 3) is None and parse_choice("", 3) is None


def test_overworld_options():
    obs = Observation((0, 0), 0, "overworld", Nav("current", 1, 2, 3, "up", "none"), decode(bytes([0x10] * 360)))
    labels = [o.label for o in legal_options(obs)]
    assert labels == ["step up", "step down", "step left", "step right", "press a", "press start"]


def test_dialogue_has_single_option():
    obs = Observation((0, 0), 0, "dialogue", Nav("current"), None)
    assert legal_options(obs) == [Option("advance")]
