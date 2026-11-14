"""Fake emulator for ROM-free tests."""

import numpy as np


class FakeScreen:
    def __init__(self):
        self.ndarray = np.zeros((144, 160, 4), dtype=np.uint8)


class FakeEmulator:
    def __init__(self, stop_after=None, fail_on_tick=False):
        self.frame_count = 0
        self.held = set()
        self.log = []
        self.screen = FakeScreen()
        self.memory = bytearray(0x10000)
        self.stopped_with = None
        self.stop_after = stop_after
        self.fail_on_tick = fail_on_tick

    def button_press(self, b):
        self.held.add(b)
        self.log.append(("press", b))

    def button_release(self, b):
        self.held.discard(b)
        self.log.append(("release", b))

    def tick(self, n, render):
        if self.fail_on_tick:
            raise RuntimeError("boom")
        if self.stop_after is not None and self.frame_count + n > self.stop_after:
            self.frame_count = self.stop_after
            return False
        self.frame_count += n
        self.screen.ndarray[0, 0, 0] = self.frame_count % 256
        return True

    def stop(self, save):
        self.stopped_with = save

    def save_state(self, f):
        f.write(self.frame_count.to_bytes(4, "little"))

    def load_state(self, f):
        data = f.read()
        if len(data) != 4:
            raise ValueError("bad state")
        self.frame_count = int.from_bytes(data, "little")
