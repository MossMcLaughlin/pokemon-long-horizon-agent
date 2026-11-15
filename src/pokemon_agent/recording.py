"""Watching a run: video with a decision panel, a live console view, and a transcript.

Video frames come from the Runner's frame sink (game time, 30 fps). Model thinking
does not advance the game, so each decision is shown as a held frame with the
panel text. Identical consecutive frames are stored once with a longer duration.
Encoding uses ffmpeg if installed, and the frames are deleted after a successful encode;
otherwise the frames and `make_video.sh` are kept for later.
"""

from __future__ import annotations

import shutil
import subprocess
import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCALE = 3
PANEL_W = 480
FPS = 30
DECISION_HOLD_S = 1.5
WRAP = 58


class Recorder:
    def __init__(self, out_dir: str | Path, header: str):
        self.dir = Path(out_dir)
        (self.dir / "frames").mkdir(parents=True, exist_ok=True)
        self.header = header
        self.panel: list[str] = []
        self.font = ImageFont.load_default(size=13)
        self.entries: list[list] = []  # [filename, duration_s]
        self._last_key = None
        self._last_game = np.zeros((144, 160, 4), np.uint8)
        self.error: str | None = None  # set when a write fails (e.g. disk full); recording stops, the run goes on

    def set_panel(self, lines: list[str], hold_s: float = 0.0) -> None:
        self.panel = lines
        self._last_key = None
        if hold_s:
            self._emit(self._last_game, hold_s)

    def add_frame(self, frame: np.ndarray, frame_count: int = 0) -> None:
        self._last_game = frame
        self._emit(frame, 1 / FPS)

    def _emit(self, game: np.ndarray, duration: float) -> None:
        if self.error:
            return
        key = (game.tobytes(), tuple(self.panel))
        if key == self._last_key and self.entries:
            self.entries[-1][1] += duration
            return
        self._last_key = key
        name = f"{len(self.entries):06d}.png"
        try:
            self._compose(game).save(self.dir / "frames" / name, compress_level=3)
        except OSError as e:
            self.error = f"recording stopped at frame {len(self.entries)}: {e}"
            return
        self.entries.append([name, duration])

    def _compose(self, game: np.ndarray) -> Image.Image:
        img = Image.new("RGB", (160 * SCALE + PANEL_W, 144 * SCALE), (24, 24, 32))
        img.paste(Image.fromarray(game).convert("RGB").resize((160 * SCALE, 144 * SCALE), Image.NEAREST), (0, 0))
        d = ImageDraw.Draw(img)
        y = 8
        for i, raw in enumerate([self.header, ""] + self.panel):
            for line in textwrap.wrap(raw, WRAP) or [""]:
                if y > 144 * SCALE - 16:
                    return img
                d.text((160 * SCALE + 10, y), line, font=self.font, fill=(255, 220, 120) if i == 0 else (230, 230, 230))
                y += 15
        return img

    def close(self) -> Path:
        """Write the ffmpeg concat list; encode video.mp4 if ffmpeg exists. Returns the output path."""
        listing = self.dir / "frames.txt"
        lines = []
        for name, dur in self.entries:
            lines += [f"file 'frames/{name}'", f"duration {dur:.4f}"]
        if self.entries:
            lines.append(f"file 'frames/{self.entries[-1][0]}'")  # concat demuxer needs the last file twice
        try:
            listing.write_text("\n".join(lines) + "\n")
        except OSError as e:
            self.error = self.error or f"could not write frames.txt: {e}"
            return listing
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "frames.txt",
               "-vf", f"fps={FPS}", "-pix_fmt", "yuv420p", "video.mp4"]
        script = self.dir / "make_video.sh"
        script.write_text("#!/bin/sh\ncd \"$(dirname \"$0\")\" && " + " ".join(
            f"'{c}'" if " " in c else c for c in cmd) + "\n")
        script.chmod(0o755)
        if shutil.which("ffmpeg") and self.entries:
            done = subprocess.run(cmd, cwd=self.dir, check=False).returncode == 0
            video = self.dir / "video.mp4"
            if done and video.exists() and video.stat().st_size > 0:
                # frames are only encoder input (~100 MB a run); the video is the record
                shutil.rmtree(self.dir / "frames", ignore_errors=True)
                listing.unlink(missing_ok=True)
                script.unlink(missing_ok=True)
                return video
        return script


class Observer:
    """Agent decision hooks. Subclasses override what they need."""

    def thinking(self, step: int, mode: str, context: str, options: list[str], model: str) -> None: ...
    def chose(self, step: int, reply: str, choice: str | None, usage) -> None: ...
    def outcome(self, step: int, choice: str, result: str, counters: dict) -> None: ...


class VideoObserver(Observer):
    def __init__(self, recorder: Recorder):
        self.rec = recorder
        self._ctx: list[str] = []

    def thinking(self, step, mode, context, options, model):
        self._ctx = [f"Decision {step} | mode: {mode}", f"model: {model}", ""] + context.splitlines()[:6] + \
            ["", "Options:"] + [f" {i + 1}. {o}" for i, o in enumerate(options)]
        self.rec.set_panel(self._ctx + ["", "Thinking..."], hold_s=0.5)

    def chose(self, step, reply, choice, usage):
        lat = f" ({usage.latency_s:.1f}s, {usage.completion_tokens} tok)" if usage else ""
        self.rec.set_panel(self._ctx + ["", f"Model{lat}: {' '.join(reply.split())[:240]}",
                                        f"Chose: {choice or 'invalid -> wait'}"], hold_s=DECISION_HOLD_S)

    def outcome(self, step, choice, result, counters):
        self.rec.set_panel([f"Doing: {choice}", f"Last result: {result}", "",
                            f"steps {counters.get('steps_confirmed', 0)} | calls {counters.get('model_calls', 0)}"
                            f" | maps {counters.get('map_transitions', 0)}"])


class ConsoleObserver(Observer):
    def chose(self, step, reply, choice, usage):
        lat = f"{usage.latency_s:.1f}s" if usage else "-"
        print(f"[{step}] reply {reply.strip()[:30]!r} ({lat}) -> {choice}", flush=True)

    def outcome(self, step, choice, result, counters):
        print(f"[{step}]   {choice} => {result} | steps {counters.get('steps_confirmed', 0)} "
              f"calls {counters.get('model_calls', 0)}", flush=True)


class TranscriptObserver(Observer):
    """transcript.md: exactly what the model saw and said, decision by decision."""

    def __init__(self, path: str | Path, header: str):
        self.f = open(path, "w", encoding="utf-8")
        self.f.write(f"# Run transcript\n\n{header}\n")

    def thinking(self, step, mode, context, options, model):
        opts = "\n".join(f"{i + 1}. {o}" for i, o in enumerate(options))
        self.f.write(f"\n## Decision {step} ({mode}, {model})\n\n```\n{context}\n\nActions:\n{opts}\n```\n")

    def chose(self, step, reply, choice, usage):
        lat = f", {usage.latency_s:.1f}s, {usage.prompt_tokens}+{usage.completion_tokens} tokens" if usage else ""
        self.f.write(f"\nReply{lat}: `{reply.strip()[:200]}` → **{choice or 'invalid (safe wait)'}**\n")

    def outcome(self, step, choice, result, counters):
        self.f.write(f"\nResult: {result}\n")
        self.f.flush()

    def close(self):
        self.f.close()
