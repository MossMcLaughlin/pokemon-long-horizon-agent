from fakes import FakeEmulator

from pokemon_agent import rom_profile as rp
from pokemon_agent.runner import Runner

BLUE = "d7037c83e1ae5b39bde3c30787637ba1d4c48ce2"


def _runner(sha1, **mem):
    emu = FakeEmulator()
    for addr, value in mem.items():
        emu.memory[int(addr, 16)] = value
    return Runner(emu, rom_sha1=sha1)


def test_unknown_rom_is_unavailable():
    r = _runner("0" * 40)
    assert rp.read_nav(r) == rp.UNAVAILABLE and rp.read_nav(r).status == "unavailable"
    assert rp.read_tile_map(r) is None


def test_nav_decodes_known_rom():
    r = _runner(BLUE, **{"D35E": 0x26, "D361": 6, "D362": 3, "C109": 0x8, "D057": 2})
    assert rp.read_nav(r) == rp.Nav("current", 0x26, 3, 6, "left", "trainer")


def test_unexpected_values_stay_unknown():
    r = _runner(BLUE, **{"C109": 0x5, "D057": 0xFF})
    nav = rp.read_nav(r)
    assert (nav.facing, nav.in_battle) == ("unknown", "unknown")


def test_tile_map_size():
    assert len(rp.read_tile_map(_runner(BLUE))) == 360
