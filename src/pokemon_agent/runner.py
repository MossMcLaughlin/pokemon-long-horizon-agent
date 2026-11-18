"""The Runner: sole owner of the PyBoy instance.

Every press, tick, read and (later) save goes through here. Each command is
bounded and returns what actually happened, measured from the emulator's own
frame counter rather than assumed from the request.
"""

from __future__ import annotations

import hashlib
import io
import os
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np

BUTTONS = ("a", "b", "start", "select", "up", "down", "left", "right")
MAX_HOLD_FRAMES = 600  # 10 s emulated
MAX_WAIT_FRAMES = 3600  # 60 s emulated


class FrameLimitReached(RuntimeError):
    """A press or wait would start past `Runner.frame_limit`: the action using it has run too long."""


@dataclass(frozen=True)
class Capture:
    """Frozen copy of the screen. Later ticks never change it."""

    epoch: int
    step: int
    frame_count: int
    frame: np.ndarray  # (144, 160, 4) RGBA uint8, read-only

    @property
    def ref(self) -> tuple[int, int]:
        return (self.epoch, self.step)


@dataclass(frozen=True)
class RunResult:
    """What a bounded command actually did."""

    epoch: int
    step: int
    frames: int  # frames the emulator actually advanced
    inputs: tuple[str, ...]  # buttons pressed (and released) during the command
    stopped: bool  # emulator reported stop (e.g. window closed) mid-command
    rejected: bool = False  # stale epoch: nothing was sent and no frame advanced


def _check_frames(name: str, value: int, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an int in [{low}, {high}], got {value!r}")


class Runner:
    def __init__(self, emulator, *, watch: bool = False, rom_sha1: str | None = None,
                 rom_path: str | Path | None = None, fixture: bool = False) -> None:
        """Wrap an already-built emulator. Use `Runner.open` for a real ROM."""
        self._emu = emulator
        self.watch = watch
        self.rom_sha1 = rom_sha1
        self.rom_path = rom_path  # for static ROM text tables (rom_profile), never for game state
        self.frame_sink = None  # optional callable(frame, frame_count) for recording
        self.record_every = 2  # sink sees every Nth frame (30 fps)
        self._closed = False
        self._fixture = fixture  # TEST FIXTURES ONLY: allows fixture_write (gameplay never opens a fixture runner)
        self.epoch = 0
        self.step = 0
        self.frame_limit = None  # frame count past which press/wait raise FrameLimitReached (one action's budget)

    @classmethod
    def open(cls, rom_path: str | Path, *, watch: bool = False, fixture: bool = False) -> Runner:
        """Boot the ROM headless at unlimited speed, or in a real-time window if `watch`."""
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # pysdl2-dll prints a UserWarning on import
            from pyboy import PyBoy
        emu = PyBoy(str(rom_path), window="SDL2" if watch else "null", sound_emulated=watch)
        emu.set_emulation_speed(1 if watch else 0)
        return cls(emu, watch=watch, rom_sha1=hashlib.sha1(Path(rom_path).read_bytes()).hexdigest(),
                   rom_path=rom_path, fixture=fixture)

    def close(self) -> None:
        """Release every button and stop without writing a .ram/.sav next to the ROM."""
        if self._closed:
            return
        self._closed = True
        try:
            for button in BUTTONS:
                self._emu.button_release(button)
        finally:
            self._emu.stop(save=False)

    def __enter__(self) -> Runner:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    @property
    def frame_count(self) -> int:
        return self._emu.frame_count

    def press(
        self, button: str, hold_frames: int = 1, release_frames: int = 1, *, epoch: int | None = None
    ) -> RunResult:
        """Hold `button` for `hold_frames`, then release and tick `release_frames`.

        The button is released even if ticking raises, so nothing stays held.
        If `epoch` is given and is not the current epoch, nothing is sent.
        """
        if button not in BUTTONS:
            raise ValueError(f"unknown button {button!r}; expected one of {BUTTONS}")
        _check_frames("hold_frames", hold_frames, 1, MAX_HOLD_FRAMES)
        _check_frames("release_frames", release_frames, 1, MAX_WAIT_FRAMES)
        self._require_open()
        if self._is_stale(epoch):
            return self._rejected()
        self._check_limit()
        start = self._emu.frame_count
        self._emu.button_press(button)
        try:
            running = self._tick(hold_frames)
        finally:
            self._emu.button_release(button)
        if running:
            running = self._tick(release_frames)
        return self._result(start, (button,), stopped=not running)

    def wait(self, frames: int, *, epoch: int | None = None) -> RunResult:
        """Advance `frames` frames with no input. Rejected if `epoch` is stale."""
        _check_frames("frames", frames, 1, MAX_WAIT_FRAMES)
        self._require_open()
        if self._is_stale(epoch):
            return self._rejected()
        self._check_limit()
        start = self._emu.frame_count
        running = self._tick(frames)
        return self._result(start, (), stopped=not running)

    def save_state(self, path: str | Path) -> None:
        """Write the emulator state to a new file. Never ticks; never overwrites.

        Called between commands, where press() guarantees no button is held.
        """
        self._require_open()
        path = Path(path)
        if path.exists():
            raise FileExistsError(path)
        buf = io.BytesIO()
        self._emu.save_state(buf)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(buf.getvalue())
        os.replace(tmp, path)

    def load_state(self, path: str | Path) -> tuple[int, int]:
        """Restore a saved state and start a new epoch. Returns the new (epoch, step).

        The epoch bumps even if loading fails, since the emulator may be half-restored.
        """
        self._require_open()
        data = Path(path).read_bytes()
        try:
            self._emu.load_state(io.BytesIO(data))
        finally:
            self.epoch += 1
        return (self.epoch, self.step)

    def run_manual(self, save_to: str | Path | None = None) -> RunResult:
        """Let a human play in the window until it is closed (the separate `play` command).

        Keyboard input goes straight from the window to the emulator. Starts a new
        epoch, since the game changed outside any agent command. Optionally saves the
        final state to a new file (checked before play starts, so no play is lost).
        """
        if not self.watch:
            raise RuntimeError("manual play needs a window (open with watch=True)")
        self._require_open()
        if save_to is not None and Path(save_to).exists():
            raise FileExistsError(save_to)
        start = self._emu.frame_count
        while self._tick(1):
            pass
        self.epoch += 1
        if save_to is not None:
            self.save_state(save_to)
        return self._result(start, ("manual",), stopped=True)

    def capture(self) -> Capture:
        """Copy the current screen. Does not advance time or the step counter."""
        self._require_open()
        frame = np.array(self._emu.screen.ndarray, copy=True)
        frame.setflags(write=False)
        return Capture(self.epoch, self.step, self._emu.frame_count, frame)

    def read_bytes(self, address: int, length: int = 1) -> bytes:
        """Raw memory read. What the agent may see is limited by the environment layer."""
        if type(address) is not int or type(length) is not int or length < 1:
            raise ValueError("address and length must be ints, length >= 1")
        if not (0 <= address and address + length <= 0x10000):
            raise ValueError(f"range {address:#x}+{length} outside 0x0000-0xFFFF")
        self._require_open()
        return bytes(self._emu.memory[address + i] for i in range(length))

    def fixture_write(self, address: int, data: bytes) -> None:
        """TEST FIXTURES ONLY (CLAUDE.md): set RAM to build a test state, e.g. items in the bag. Refused unless
        the runner was opened with `fixture=True`; the agent and the CLI never do that."""
        if not self._fixture:
            raise PermissionError("fixture_write is for test fixtures only (Runner.open(..., fixture=True))")
        self._require_open()
        for i, b in enumerate(data):
            self._emu.memory[address + i] = b

    def _tick(self, frames: int) -> bool:
        """Advance `frames`; with a frame sink, frame by frame so every Nth frame is recorded."""
        if self.frame_sink is None:
            return self._emu.tick(frames, True)
        for _ in range(frames):
            running = self._emu.tick(1, True)
            if self._emu.frame_count % self.record_every == 0:
                self.frame_sink(np.array(self._emu.screen.ndarray, copy=True), self._emu.frame_count)
            if not running:
                return False
        return True

    def _check_limit(self) -> None:
        if self.frame_limit is not None and self._emu.frame_count >= self.frame_limit:
            raise FrameLimitReached(f"frame {self._emu.frame_count} >= limit {self.frame_limit}")

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("runner is closed")

    def _is_stale(self, epoch: int | None) -> bool:
        return epoch is not None and epoch != self.epoch

    def _rejected(self) -> RunResult:
        return RunResult(self.epoch, self.step, 0, (), stopped=False, rejected=True)

    def _result(self, start: int, inputs: tuple[str, ...], stopped: bool) -> RunResult:
        self.step += 1
        return RunResult(self.epoch, self.step, self._emu.frame_count - start, inputs, stopped)
