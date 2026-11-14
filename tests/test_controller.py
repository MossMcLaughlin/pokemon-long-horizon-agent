"""ROM-free controller checks: rejections never touch the emulator."""

from fakes import FakeEmulator

from pokemon_agent.controller import step
from pokemon_agent.runner import Runner

BLUE = "d7037c83e1ae5b39bde3c30787637ba1d4c48ce2"


def test_invalid_direction_rejected_without_input():
    emu = FakeEmulator()
    res = step(Runner(emu, rom_sha1=BLUE), "north", epoch=0)
    assert (res.termination, res.reason, res.frames, res.inputs) == ("rejected", "invalid_direction", 0, ())
    assert emu.log == [] and emu.frame_count == 0


def test_stale_epoch_rejected_without_input():
    emu = FakeEmulator()
    r = Runner(emu, rom_sha1=BLUE)
    r.epoch = 3
    res = step(r, "up", epoch=2)
    assert (res.termination, res.reason) == ("rejected", "stale_epoch")
    assert emu.log == [] and emu.frame_count == 0


def test_unknown_rom_rejected_without_input():
    emu = FakeEmulator()
    res = step(Runner(emu, rom_sha1="0" * 40), "up", epoch=0)
    assert res.termination == "rejected" and emu.log == []


def test_advance_stale_epoch_rejected_without_input():
    from pokemon_agent.controller import advance_one_page

    emu = FakeEmulator()
    r = Runner(emu, rom_sha1=BLUE)
    r.epoch = 1
    res = advance_one_page(r, epoch=0)
    assert (res.termination, res.reason) == ("rejected", "stale_epoch") and emu.log == []


def test_select_stale_epoch_rejected_without_input():
    from pokemon_agent.controller import select_visible_option

    emu = FakeEmulator()
    r = Runner(emu, rom_sha1=BLUE)
    r.epoch = 1
    res = select_visible_option(r, "YES", epoch=0)
    assert (res.termination, res.reason) == ("rejected", "stale_epoch") and emu.log == []
