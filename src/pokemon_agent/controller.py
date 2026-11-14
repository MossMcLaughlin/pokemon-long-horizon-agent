"""Controller: bounded, state-aware actions that report what actually happened.

Every action takes the caller's epoch; a stale epoch is rejected with no input.
Outcomes come from observations after the input, never from input counts.
"""

from __future__ import annotations

from dataclasses import dataclass

from pokemon_agent.environment import Observation, observe
from pokemon_agent.runner import Runner

DIRECTIONS = ("up", "down", "left", "right")

# Calibrated on the ROM (docs/DECISIONS.md D-010): the game reads the joypad every
# other frame, so a 2-frame tap is seen exactly once. From another facing it only
# turns; from the same facing it commits exactly one tile (coords update ~15 frames in).
STEP_TAP_FRAMES = 2
TURN_SETTLE_FRAMES = 8  # after a facing change with no movement, the turn is done
STEP_MAX_FRAMES = 40  # > one 16-frame walk plus input latency
TRANSITION_MAX_FRAMES = 180  # map change -> fade -> new scene drawn and still


@dataclass(frozen=True)
class ActionResult:
    termination: str  # completed | interrupted | no_progress | budget_exhausted | uncertain | rejected
    reason: str
    outcomes: tuple[str, ...]
    frames: int
    inputs: tuple[str, ...]
    before: Observation | None
    after: Observation | None
    text_pages: tuple = ()
    choice: object = None
    issues: tuple[str, ...] = ()


def _rejected(reason: str, before: Observation | None = None) -> ActionResult:
    return ActionResult("rejected", reason, (), 0, (), before, before)


def step(runner: Runner, direction: str, *, epoch: int) -> ActionResult:
    """Attempt one local move toward `direction` and report its observed effect."""
    if direction not in DIRECTIONS:
        return _rejected("invalid_direction")
    if epoch != runner.epoch:
        return _rejected("stale_epoch")
    before = observe(runner)
    if before.mode != "overworld":
        return _rejected(f"precondition_mode_{before.mode}", before)
    if before.nav.status != "current":
        return _rejected("precondition_nav_unavailable", before)

    start = runner.frame_count
    press = runner.press(direction, hold_frames=STEP_TAP_FRAMES, release_frames=1, epoch=epoch)
    if press.stopped:
        return ActionResult("emulator_stopped", "emulator_stopped", (), press.frames, press.inputs, before, None)

    b = before.nav
    turned_at = None
    while True:
        now = observe(runner)
        n = now.nav
        elapsed = runner.frame_count - start
        result = lambda term, reason, outcomes, issues=(): ActionResult(  # noqa: E731
            term, reason, outcomes, runner.frame_count - start, press.inputs, before, now, issues=issues
        )
        if n.in_battle in ("wild", "trainer"):
            return result("interrupted", "battle_started", ("battle_started",))
        if n.map_id != b.map_id or now.mode == "transition":
            return _finish_transition(runner, start, press.inputs, before)
        if now.mode != "overworld":
            return result("interrupted", f"{now.mode}_appeared", (f"{now.mode}_appeared",))
        if (n.x, n.y) != (b.x, b.y):
            return result("completed", "position_changed", ("position_changed",))
        if n.facing != b.facing:
            turned_at = turned_at if turned_at is not None else elapsed
            if elapsed - turned_at >= TURN_SETTLE_FRAMES:
                return result("completed", "turn_only", ("turn_only",))
        if elapsed >= STEP_MAX_FRAMES:
            if n.facing == "unknown":
                return result("uncertain", "facing_unknown", ())
            if b.facing != direction:
                # A wall still lets the player turn; no turn at all means the game ignored
                # the input (e.g. ~24 frames after a warp). Not evidence of a blockage.
                return result("no_progress", "input_ignored", ("input_ignored",))
            return result("no_progress", "no_progress", ("possible_blockage",))
        runner.wait(1)


def _finish_transition(runner: Runner, start: int, inputs: tuple[str, ...], before: Observation) -> ActionResult:
    """Map/scene changed: wait (bounded) until the new scene is drawn and still, then report it."""
    seen_blank = False
    prev = None
    while True:
        now = observe(runner)
        frame = runner.capture().frame
        still = prev is not None and (frame == prev).all()
        prev = frame
        seen_blank = seen_blank or now.mode == "transition"
        frames = runner.frame_count - start
        if seen_blank and still and now.mode != "transition" and now.nav.status == "current":
            return ActionResult("interrupted", "scene_transition", ("scene_transition", "map_changed")
                                if now.nav.map_id != before.nav.map_id else ("scene_transition",),
                                frames, inputs, before, now)
        if frames >= TRANSITION_MAX_FRAMES:
            return ActionResult("uncertain", "transition_in_progress", ("scene_transition",),
                                frames, inputs, before, now, issues=("nav_transitional",))
        runner.wait(1)
