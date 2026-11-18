"""ROM-free Runner tests against a fake emulator."""

import pytest
from fakes import FakeEmulator

from pokemon_agent.runner import BUTTONS, MAX_HOLD_FRAMES, MAX_WAIT_FRAMES, Runner


def test_press_holds_then_releases_and_counts_frames():
    emu = FakeEmulator()
    r = Runner(emu)
    res = r.press("a", hold_frames=3, release_frames=2)
    assert emu.log == [("press", "a"), ("release", "a")]
    assert emu.held == set()
    assert (res.frames, res.inputs, res.stopped, res.step, res.epoch) == (5, ("a",), False, 1, 0)


def test_press_releases_even_if_tick_raises():
    emu = FakeEmulator(fail_on_tick=True)
    with pytest.raises(RuntimeError):
        Runner(emu).press("b")
    assert emu.held == set()


def test_stop_mid_command_reports_actual_frames():
    emu = FakeEmulator(stop_after=4)
    res = Runner(emu).wait(10)
    assert res.stopped and res.frames == 4


@pytest.mark.parametrize("button", ["A", "x", "", None])
def test_unknown_button_rejected_without_input(button):
    emu = FakeEmulator()
    with pytest.raises(ValueError):
        Runner(emu).press(button)
    assert emu.log == [] and emu.frame_count == 0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"hold_frames": 0},
        {"hold_frames": MAX_HOLD_FRAMES + 1},
        {"release_frames": 0},
        {"release_frames": MAX_WAIT_FRAMES + 1},
        {"hold_frames": 1.5},
        {"hold_frames": True},
    ],
)
def test_press_frame_bounds(kwargs):
    emu = FakeEmulator()
    with pytest.raises(ValueError):
        Runner(emu).press("a", **kwargs)
    assert emu.log == [] and emu.frame_count == 0


@pytest.mark.parametrize("frames", [0, -1, MAX_WAIT_FRAMES + 1, 2.0])
def test_wait_bounds(frames):
    emu = FakeEmulator()
    with pytest.raises(ValueError):
        Runner(emu).wait(frames)
    assert emu.frame_count == 0


def test_step_counter_and_capture_is_frozen():
    emu = FakeEmulator()
    r = Runner(emu)
    r.wait(1)
    cap = r.capture()
    assert (cap.step, cap.frame_count, cap.frame[0, 0, 0]) == (1, 1, 1)
    r.wait(1)
    assert cap.frame[0, 0, 0] == 1 and r.step == 2
    with pytest.raises(ValueError):
        cap.frame[0, 0, 0] = 9


def test_close_releases_all_and_never_saves():
    emu = FakeEmulator()
    r = Runner(emu)
    r.close()
    r.close()
    assert emu.stopped_with is False
    assert {b for op, b in emu.log if op == "release"} == set(BUTTONS)
    with pytest.raises(RuntimeError):
        r.wait(1)


def test_read_bytes_bounds():
    emu = FakeEmulator()
    emu.memory[0xFFF8] = 7
    r = Runner(emu)
    assert r.read_bytes(0xFFF8) == b"\x07"
    for addr, n in [(-1, 1), (0xFFFF, 2), (0, 0)]:
        with pytest.raises(ValueError):
            r.read_bytes(addr, n)


def test_save_then_load_restores_and_bumps_epoch(tmp_path):
    emu = FakeEmulator()
    r = Runner(emu)
    r.wait(5)
    r.save_state(tmp_path / "s.state")
    r.wait(7)
    assert r.load_state(tmp_path / "s.state") == (1, 2)
    assert emu.frame_count == 5 and r.epoch == 1
    assert not (tmp_path / "s.state.tmp").exists()


def test_save_refuses_to_overwrite(tmp_path):
    path = tmp_path / "s.state"
    path.write_bytes(b"keep")
    with pytest.raises(FileExistsError):
        Runner(FakeEmulator()).save_state(path)
    assert path.read_bytes() == b"keep"


def test_failed_load_still_bumps_epoch(tmp_path):
    path = tmp_path / "bad.state"
    path.write_bytes(b"x")
    r = Runner(FakeEmulator())
    with pytest.raises(ValueError):
        r.load_state(path)
    assert r.epoch == 1


def test_stale_epoch_rejected_with_zero_inputs(tmp_path):
    emu = FakeEmulator()
    r = Runner(emu)
    r.save_state(tmp_path / "s.state")
    old = r.capture().ref
    r.load_state(tmp_path / "s.state")
    emu.log.clear()
    for res in (r.press("a", epoch=old[0]), r.wait(10, epoch=old[0])):
        assert res.rejected and res.frames == 0 and res.inputs == ()
        assert (res.epoch, res.step) == (1, 0)
    assert emu.log == [] and emu.frame_count == 0 and r.step == 0
    assert not r.press("a", epoch=1).rejected


def test_manual_play_runs_until_close_saves_and_bumps_epoch(tmp_path):
    emu = FakeEmulator(stop_after=50)
    r = Runner(emu, watch=True)
    res = r.run_manual(tmp_path / "after.state")
    assert res.stopped and res.frames == 50 and r.epoch == 1
    assert (tmp_path / "after.state").exists()


def test_manual_play_refuses_existing_save_before_playing(tmp_path):
    (tmp_path / "x.state").write_bytes(b"keep")
    emu = FakeEmulator(stop_after=50)
    with pytest.raises(FileExistsError):
        Runner(emu, watch=True).run_manual(tmp_path / "x.state")
    assert emu.frame_count == 0


def test_manual_play_needs_window():
    with pytest.raises(RuntimeError):
        Runner(FakeEmulator()).run_manual()


def test_frame_sink_sees_every_second_frame():
    emu = FakeEmulator()
    r = Runner(emu)
    seen = []
    r.frame_sink = lambda frame, n: seen.append(n)
    res = r.press("a", hold_frames=3, release_frames=2)
    r.wait(4)
    assert res.frames == 5 and seen == [2, 4, 6, 8]


def test_frame_limit_raises_before_sending_anything():
    from pokemon_agent.runner import FrameLimitReached
    emu = FakeEmulator()
    r = Runner(emu)
    r.frame_limit = 5
    r.wait(5)
    with pytest.raises(FrameLimitReached):
        r.press("up")
    with pytest.raises(FrameLimitReached):
        r.wait(1)
    assert emu.log == [] and emu.held == set() and emu.frame_count == 5


def test_execute_ends_a_runaway_option_at_the_action_frame_limit(monkeypatch):
    """TEST-FREE3: one explore bumped a wall for 3 hours. Whatever loop a skill gets into, execute ends it."""
    from pokemon_agent import options

    def runaway(runner, option, epoch, memory):
        while True:
            runner.wait(600)

    monkeypatch.setattr(options, "_execute", runaway)
    r = Runner(FakeEmulator())
    out = options.execute(r, options.Option("wait"), r.epoch)
    assert (out.termination, out.reason) == ("budget_exhausted", "action_frame_limit")
    assert options.ACTION_MAX_FRAMES <= out.frames < options.ACTION_MAX_FRAMES + 600 and r.frame_limit is None
