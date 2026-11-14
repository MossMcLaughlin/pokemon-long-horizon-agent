"""The Runner: sole owner of the PyBoy instance.

Every press, tick, read and (later) save goes through here. Each command is
bounded and returns what actually happened, measured from the emulator's own
frame counter rather than assumed from the request.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np

BUTTONS = ("a", "b", "start", "select", "up", "down", "left", "right")
MAX_HOLD_FRAMES = 600  # 10 s emulated
MAX_WAIT_FRAMES = 3600  # 60 s emulated


@dataclass(frozen=True)
class Capture:
    """Frozen copy of the screen. Later ticks never change it."""

    epoch: int
    step: int
    frame_count: int
    frame: np.ndarray  # (144, 160, 4) RGBA uint8, read-only


@dataclass(frozen=True)
class RunResult:
    """What a bounded command actually did."""

    epoch: int
    step: int
    frames: int  # frames the emulator actually advanced
    inputs: tuple[str, ...]  # buttons pressed (and released) during the command
    stopped: bool  # emulator reported stop (e.g. window closed) mid-command


def _check_frames(name: str, value: int, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an int in [{low}, {high}], got {value!r}")


class Runner:
    def __init__(self, emulator) -> None:
        """Wrap an already-built emulator. Use `Runner.open` for a real ROM."""
        self._emu = emulator
        self._closed = False
        self.epoch = 0
        self.step = 0

    @classmethod
    def open(cls, rom_path: str | Path) -> Runner:
        """Boot the ROM headless at unlimited speed."""
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # pysdl2-dll prints a UserWarning on import
            from pyboy import PyBoy
        emu = PyBoy(str(rom_path), window="null", sound_emulated=False)
        emu.set_emulation_speed(0)
        return cls(emu)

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

    def press(self, button: str, hold_frames: int = 1, release_frames: int = 1) -> RunResult:
        """Hold `button` for `hold_frames`, then release and tick `release_frames`.

        The button is released even if ticking raises, so nothing stays held.
        """
        if button not in BUTTONS:
            raise ValueError(f"unknown button {button!r}; expected one of {BUTTONS}")
        _check_frames("hold_frames", hold_frames, 1, MAX_HOLD_FRAMES)
        _check_frames("release_frames", release_frames, 1, MAX_WAIT_FRAMES)
        self._require_open()
        start = self._emu.frame_count
        self._emu.button_press(button)
        try:
            running = self._emu.tick(hold_frames, True)
        finally:
            self._emu.button_release(button)
        if running:
            running = self._emu.tick(release_frames, True)
        return self._result(start, (button,), stopped=not running)

    def wait(self, frames: int) -> RunResult:
        """Advance `frames` frames with no input."""
        _check_frames("frames", frames, 1, MAX_WAIT_FRAMES)
        self._require_open()
        start = self._emu.frame_count
        running = self._emu.tick(frames, True)
        return self._result(start, (), stopped=not running)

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

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("runner is closed")

    def _result(self, start: int, inputs: tuple[str, ...], stopped: bool) -> RunResult:
        self.step += 1
        return RunResult(self.epoch, self.step, self._emu.frame_count - start, inputs, stopped)
