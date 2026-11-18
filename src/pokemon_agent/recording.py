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

W, H = 1280, 720  # 720p: game x4 (640x576) top-left, status strip below it, panel on the right
SCALE = 4
PANEL_X = 160 * SCALE
STATUS_Y = 144 * SCALE
FPS = 30
DECISION_HOLD_S = 2.0  # time to read the model's reason in the video
LINE_H = 18
WRAP = 66
COLORS = {"head": (255, 220, 120), "dim": (150, 150, 165), "text": (230, 230, 230), "think": (140, 210, 255),
          "pick": (255, 255, 255), "ok": (130, 220, 140), "bad": (240, 130, 120),
          "plan": (255, 190, 110)}
FONTS = ("/System/Library/Fonts/Menlo.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf")
MIN_FREE_BYTES = 2**30  # stop saving frames below 1 GB free (TEST-FREE3 filled the disk: 8.3 GB of frames in 3 hours)
DISK_CHECK_EVERY = 300  # frames between free-space checks
PART_FRAMES = 2000  # frames kept as PNGs (~230 MB) before they are encoded into a video part and deleted
BAD_RESULTS = ("no_progress", "input_ignored", "turn_only", "invalid", "rejected", "no_more_leads", "uncertain")


class Recorder:
    """Composes each frame: game, status strip, current options, and a scrolling thought log."""

    def __init__(self, out_dir: str | Path, header: str):
        self.dir = Path(out_dir)
        (self.dir / "frames").mkdir(parents=True, exist_ok=True)
        self.header = header
        self.status: list[str] = []
        self.options: list[str] = []
        self.log: list[tuple[str, str]] = []  # (style, text), newest last; drawn bottom-aligned
        self.font = _font(15)
        self.entries: list[list] = []  # [filename, duration_s]
        self._last_key = None
        self._last_game = np.zeros((144, 160, 4), np.uint8)
        self.error: str | None = None  # set when a write fails (e.g. disk full); recording stops, the run goes on
        self.parts: list[str] = []  # encoded video parts, in order (frames before `_part_start` are in them)
        self._part_start = 0

    def set_panel(self, *, status=None, options=None, hold_s: float = 0.0) -> None:
        if status is not None:
            self.status = status
        if options is not None:
            self.options = options
        self._last_key = None
        if hold_s:
            self._emit(self._last_game, hold_s)

    def add_frame(self, frame: np.ndarray, frame_count: int = 0) -> None:
        self._last_game = frame
        self._emit(frame, 1 / FPS)

    def _emit(self, game: np.ndarray, duration: float) -> None:
        if self.error:
            return
        key = (game.tobytes(), tuple(self.status), tuple(self.options), len(self.log), self.log[-1:] and self.log[-1])
        if key == self._last_key and self.entries:
            self.entries[-1][1] += duration
            return
        self._last_key = key
        name = f"{len(self.entries):06d}.png"
        if len(self.entries) % DISK_CHECK_EVERY == 0 and (free := shutil.disk_usage(self.dir).free) < MIN_FREE_BYTES:
            self.error = f"recording stopped at frame {len(self.entries)}: only {free // 2**20} MB free on disk"
            return
        try:
            self._compose(game).save(self.dir / "frames" / name, compress_level=3)
        except OSError as e:
            self.error = f"recording stopped at frame {len(self.entries)}: {e}"
            return
        self.entries.append([name, duration])
        if len(self.entries) - self._part_start > PART_FRAMES:
            self._encode_part(len(self.entries) - 1)  # all but the newest frame, whose duration may still grow

    def _text(self, d, x, y, text, style="text"):
        d.text((x, y), text, font=self.font, fill=COLORS[style])

    def _compose(self, game: np.ndarray) -> Image.Image:
        img = Image.new("RGB", (W, H), (24, 24, 32))
        img.paste(Image.fromarray(game).convert("RGB").resize((160 * SCALE, 144 * SCALE), Image.NEAREST), (0, 0))
        d = ImageDraw.Draw(img)
        y = STATUS_Y + 8
        for line in self.status[:7]:
            self._text(d, 10, y, line[:WRAP], "text")
            y += LINE_H
        x, y = PANEL_X + 12, 8
        for line in textwrap.wrap(self.header, WRAP):
            self._text(d, x, y, line, "head")
            y += LINE_H
        if self.options:
            y += 4
            self._text(d, x, y, "Options offered:", "dim")
            y += LINE_H
            rows = [ln for o in self.options for ln in textwrap.wrap(o, WRAP, subsequent_indent="    ")]
            for line in rows[:16]:
                self._text(d, x, y, line, "text")
                y += LINE_H
        y += 6
        d.line([(x, y), (W - 12, y)], fill=COLORS["dim"])
        self._text(d, x, y + 4, "Thought log (newest at bottom)", "dim")
        top = y + 4 + LINE_H + 4
        rows = []
        for style, text in self.log[-40:]:
            indent = "" if style in ("head", "plan") else "   "
            rows += [(style, (indent if i else "") + ln) for i, ln in
                     enumerate(textwrap.wrap(text, WRAP - 3, subsequent_indent=indent) or [""])]
        fit = max(0, (H - 8 - top) // LINE_H)
        for i, (style, text) in enumerate(rows[-fit:] if fit else []):
            self._text(d, x, top + i * LINE_H, text, style)
        return img

    def _encode(self, entries: list, listing: str, out: str) -> bool:
        """Encode `entries` (frame, duration) into `out` with ffmpeg; on success delete those frames."""
        lines = []
        for name, dur in entries:
            lines += [f"file 'frames/{name}'", f"duration {dur:.4f}"]
        lines.append(f"file 'frames/{entries[-1][0]}'")  # concat demuxer needs the last file twice
        try:
            (self.dir / listing).write_text("\n".join(lines) + "\n")
        except OSError as e:
            self.error = self.error or f"could not write {listing}: {e}"
            return False
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listing,
               "-vf", f"fps={FPS}", "-pix_fmt", "yuv420p", out]
        if not shutil.which("ffmpeg") or subprocess.run(cmd, cwd=self.dir, check=False).returncode != 0:
            return False
        video = self.dir / out
        if not video.exists() or video.stat().st_size == 0:
            return False
        for name, _ in entries:
            (self.dir / "frames" / name).unlink(missing_ok=True)
        (self.dir / listing).unlink(missing_ok=True)
        return True

    def _encode_part(self, stop: int) -> None:
        """Encode frames [_part_start, stop) into the next part, so frames on disk stay bounded on a long run."""
        part = f"part{len(self.parts):03d}.mp4"
        if self._encode(self.entries[self._part_start:stop], "part.txt", part):
            self.parts.append(part)
            self._part_start = stop

    def close(self) -> Path:
        """Encode the frames left and join the parts into video.mp4 if ffmpeg exists. Returns the output path:
        video.mp4, or make_video.sh (with frames.txt and any parts) to encode the frames left by hand."""
        rest = self.entries[self._part_start:]
        if rest and self._encode(rest, "part.txt", f"part{len(self.parts):03d}.mp4"):
            self.parts.append(f"part{len(self.parts):03d}.mp4")
            rest = []
        video = self.dir / "video.mp4"
        if self.parts and not rest:
            if len(self.parts) == 1:
                (self.dir / self.parts[0]).rename(video)
                self.parts = []
            else:
                (self.dir / "parts.txt").write_text("".join(f"file '{p}'\n" for p in self.parts))
                cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "parts.txt",
                       "-c", "copy", "video.mp4"]
                if subprocess.run(cmd, cwd=self.dir, check=False).returncode == 0 and video.exists():
                    for p in self.parts + ["parts.txt"]:
                        (self.dir / p).unlink(missing_ok=True)
                    self.parts = []
            if not self.parts:
                shutil.rmtree(self.dir / "frames", ignore_errors=True)
                return video
        # no ffmpeg, or an encode failed: leave the frames and a script that encodes them
        listing = self.dir / "frames.txt"
        lines = []
        for name, dur in rest:
            lines += [f"file 'frames/{name}'", f"duration {dur:.4f}"]
        if rest:
            lines.append(f"file 'frames/{rest[-1][0]}'")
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
        return script


def _font(size: int):
    """A monospace system font with accents (é), else Pillow's default."""
    for path in FONTS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _short(label: str) -> str:
    """Option label for the video: drop the prompt-only explanation."""
    return label.replace("; also tries edges along the way", "")


def split_reply(reply: str) -> str:
    """The reason text without the ANSWER line."""
    return " ".join(ln.strip() for ln in (reply or "").splitlines()
                    if ln.strip() and not ln.strip().upper().startswith("ANSWER:"))


class Observer:
    """Agent decision hooks. Subclasses override what they need."""

    def thinking(self, step: int, mode: str, context: str, options: list[str], model: str) -> None: ...
    def chose(self, step: int, reply: str, choice: str | None, usage) -> None: ...
    def outcome(self, step: int, choice: str, result: str, counters: dict) -> None: ...
    def planned(self, step: int, reason: str, plan: str) -> None: ...


def _position(context: str) -> str:
    for line in context.splitlines():
        if line.startswith("Position: "):
            return line[len("Position: "):].replace(" (current)", "")
    return "position unknown"


class VideoObserver(Observer):
    def __init__(self, recorder: Recorder):
        self.rec = recorder
        self._counters = "steps 0 | calls 0 | maps 0"

    def thinking(self, step, mode, context, options, model):
        pos = _position(context)
        self.rec.log.append(("head", f"#{step}  {mode}, {pos}"))
        self.rec.log.append(("dim", "thinking..."))
        self.rec.set_panel(status=[f"Decision {step}   mode: {mode}", pos, f"model: {model}", self._counters],
                           options=[f"{i + 1}. {_short(o)}" for i, o in enumerate(options)], hold_s=0.3)

    def chose(self, step, reply, choice, usage):
        if self.rec.log and self.rec.log[-1] == ("dim", "thinking..."):
            self.rec.log.pop()
        reason = split_reply(reply)
        lat = f"  ({usage.latency_s:.1f}s)" if usage else ""
        self.rec.log.append(("think", f'"{reason or reply.strip()}"{lat}'))
        self.rec.log.append(("pick", f"-> {_short(choice)}" if choice else "-> invalid reply: safe wait"))
        self.rec.set_panel(hold_s=DECISION_HOLD_S)

    def planned(self, step, reason, plan):
        self.rec.log.append(("plan", f"PLAN #{step} ({reason})"))
        self.rec.log += [("plan", ln.strip()) for ln in plan.splitlines() if ln.strip()]
        self.rec.set_panel(hold_s=DECISION_HOLD_S + 1.0)

    def outcome(self, step, choice, result, counters):
        bad = any(b in result for b in BAD_RESULTS)
        self.rec.log.append(("bad" if bad else "ok", f"= {result}"))
        self._counters = (f"steps {counters.get('steps_confirmed', 0)} | calls {counters.get('model_calls', 0)}"
                          f" | maps {counters.get('map_transitions', 0)}")
        self.rec.set_panel(status=self.rec.status[:3] + [self._counters], hold_s=0.3)


class ConsoleObserver(Observer):
    """Live terminal trace: plans, the model's full reason, its pick and the result."""

    def planned(self, step, reason, plan):
        print(f"\n[{step}] PLAN ({reason}):\n  " + "\n  ".join(plan.splitlines()), flush=True)

    def thinking(self, step, mode, context, options, model):
        print(f"\n[{step}] {mode} | {_position(context)}", flush=True)

    def chose(self, step, reply, choice, usage):
        reason = split_reply(reply)
        lat = f"{usage.latency_s:.1f}s" if usage else "-"
        print(f"  thinks ({lat}): {reason or reply.strip()}", flush=True)
        print(f"  -> {choice or 'invalid reply: safe wait'}", flush=True)

    def outcome(self, step, choice, result, counters):
        print(f"  = {result} | steps {counters.get('steps_confirmed', 0)} calls {counters.get('model_calls', 0)}"
              f" maps {counters.get('map_transitions', 0)}", flush=True)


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
        self.f.write(f"\nReply{lat}:\n\n> " + "\n> ".join(reply.strip().splitlines() or [""])
                     + f"\n\n→ **{choice or 'invalid (safe wait)'}**\n")

    def planned(self, step, reason, plan):
        self.f.write(f"\n## Plan before decision {step} ({reason})\n\n```\n{plan}\n```\n")

    def outcome(self, step, choice, result, counters):
        self.f.write(f"\nResult: {result}\n")
        self.f.flush()

    def close(self):
        self.f.close()
