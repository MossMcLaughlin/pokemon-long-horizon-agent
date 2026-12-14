"""Controller: bounded, state-aware actions that report what actually happened.

Every action takes the caller's epoch; a stale epoch is rejected with no input.
Outcomes come from observations after the input, never from input counts.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from pokemon_agent.environment import Observation, observe
from pokemon_agent.runner import Runner
from pokemon_agent.screen import cell_drawn
from pokemon_agent.screen_map import LEDGE

DIRECTIONS = ("up", "down", "left", "right")

# Calibrated on the ROM (tests/test_controller_rom.py): the game reads the joypad every
# other frame, so a 2-frame tap is seen exactly once. From another facing it only
# turns; from the same facing it commits exactly one tile (coords update ~15 frames in).
STEP_TAP_FRAMES = 2
TURN_SETTLE_FRAMES = 8  # after a facing change with no movement, the turn is done
STEP_MAX_FRAMES = 40  # > one 16-frame walk plus input latency
TRANSITION_MAX_FRAMES = 180  # map change -> fade -> new scene drawn and still
# A ledge jump (D-103, measured in Viridian): one tap; coords reach the ledge cell at frame 20 and the landing cell at
# 37; the hop animation ends ~10 frames later, and input is read again after it.
JUMP_MAX_FRAMES = 60
JUMP_LAND_FRAMES = 12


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
            if before.screen_map is not None and before.screen_map.cells.get((n.x, n.y)) in LEDGE.values():
                return _finish_jump(runner, start, press.inputs, before, (n.x, n.y))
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


def _finish_jump(runner: Runner, start: int, inputs: tuple[str, ...], before: Observation, ledge) -> ActionResult:
    """The step went onto a ledge: the game carries on to the cell beyond it. Wait (bounded) for the landing and the
    end of the hop, then report one move from the start cell to the landing cell (memory keeps it one-way)."""
    landed = None
    while runner.frame_count - start < JUMP_MAX_FRAMES:
        runner.wait(1)
        now = observe(runner)
        if (now.nav.x, now.nav.y) != ledge:
            landed = runner.frame_count
            break
    while landed is not None and runner.frame_count - landed < JUMP_LAND_FRAMES:
        runner.wait(1)
    now = observe(runner)
    if now.nav.in_battle in ("wild", "trainer"):
        return ActionResult("interrupted", "battle_started", ("battle_started", "jumped_ledge"),
                            runner.frame_count - start, inputs, before, now)
    return ActionResult("completed", "position_changed", ("position_changed", "jumped_ledge"),
                        runner.frame_count - start, inputs, before, now)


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
            now = _step_out_of_door(runner, now)
            frames = runner.frame_count - start
            return ActionResult("interrupted", "scene_transition", ("scene_transition", "map_changed")
                                if now.nav.map_id != before.nav.map_id else ("scene_transition",),
                                frames, inputs, before, now)
        if frames >= TRANSITION_MAX_FRAMES:
            return ActionResult("uncertain", "transition_in_progress", ("scene_transition",),
                                frames, inputs, before, now, issues=("nav_transitional",))
        runner.wait(1)


STEP_OUT_WAIT_FRAMES = 20  # measured: the game starts its step out of an outdoor door 12 frames after the scene is still
STEP_OUT_MAX_FRAMES = 40  # that step: 16 frames of walking, then a still frame


def _step_out_of_door(runner: Runner, now: Observation) -> Observation:
    """After a warp onto a door, the game itself walks the player one step out of it (D-039). If the player
    arrived on an exit cell, watch briefly for that move and return the observation once it has finished;
    otherwise (e.g. an indoor mat, where nothing happens) return `now` unchanged."""
    here = (now.nav.x, now.nav.y)
    if now.screen_map is None or now.screen_map.cells.get(here) != "D":
        return now
    start = runner.frame_count
    while runner.frame_count - start < STEP_OUT_WAIT_FRAMES:
        runner.wait(1)
        moved = observe(runner)
        if (moved.nav.x, moved.nav.y) != here:
            break
    else:
        return now
    prev = None
    while runner.frame_count - start < STEP_OUT_MAX_FRAMES:
        frame = runner.capture().frame
        if prev is not None and (frame == prev).all():
            break
        prev = frame
        runner.wait(1)
    return observe(runner)


# Dialogue (D-011). Measured on FAST text: one character per frame; ▼ appears the frame
# a page finishes and blinks on a ~78-frame cycle (~40 on / ~38 off).
PROMPT_BLINK_CYCLE = 80
READY_MAX_FRAMES = 600  # printing plus any scripted pause before the page is readable
INSPECT_MAX_FRAMES = 60  # A -> visible change (scroll starts ~4 frames after A)
A_TAP_FRAMES = 2


@dataclass(frozen=True)
class TextPage:
    lines: tuple[str, ...]
    partial: bool
    prompt: bool  # ▼ was visible when recorded
    frame_count: int


def _dialogue_lines(obs: Observation) -> tuple[str, ...] | None:
    box = obs.screen.dialogue if obs.screen else None
    return tuple(ln.text.strip() for ln in box.lines) if box else None


def _page(obs: Observation) -> TextPage:
    box = obs.screen.dialogue
    return TextPage(_dialogue_lines(obs), any(ln.partial for ln in box.lines), box.prompt, obs.frame_count)


def advance_one_page(runner: Runner, *, epoch: int) -> ActionResult:
    """Wait for the visible dialogue page to be readable, record it, press A once, report.

    Readable = ▼ drawn on the rendered screen, or the text unchanged for a full ▼ blink cycle without any ▼
    (a page that waits with no arrow; flagged `no_prompt`). Stops without pressing if the
    mode changes first. Never presses A more than once.
    """
    if epoch != runner.epoch:
        return _rejected("stale_epoch")
    before = observe(runner)
    if before.mode != "dialogue":
        return _rejected(f"precondition_mode_{before.mode}", before)

    start = runner.frame_count

    def result(term, reason, outcomes, after, pages=(), inputs=(), issues=()):
        return ActionResult(term, reason, outcomes, runner.frame_count - start, inputs, before, after,
                            text_pages=tuple(pages), issues=tuple(issues))

    # 1. Wait for readability without input.
    lines, stable_since, issues = None, start, []
    while True:
        now = observe(runner)
        if now.mode != "dialogue":
            return _boundary(result, now, "before_press")
        current = _dialogue_lines(now)
        if current != lines:
            lines, stable_since = current, runner.frame_count
        # ▼ reaches the tile buffer before the screen shows it and before the game polls
        # for A (measured: an A on that frame is missed). Wait until a player could see it.
        box = now.screen.dialogue
        if box.prompt and lines and cell_drawn(runner.capture().frame, *box.prompt_at):
            break
        if lines and runner.frame_count - stable_since >= PROMPT_BLINK_CYCLE:
            issues.append("no_prompt")
            break
        if runner.frame_count - start >= READY_MAX_FRAMES:
            return result("uncertain", "readiness_unknown", (), now, issues=("readiness_unknown",))
        runner.wait(1)

    page = _page(now)
    # 2. One A.
    press = runner.press("a", hold_frames=A_TAP_FRAMES, release_frames=1, epoch=epoch)
    if press.stopped:
        return result("emulator_stopped", "emulator_stopped", (), None, [page], press.inputs)
    # 3. Inspect.
    pressed_at = runner.frame_count
    while True:
        now = observe(runner)
        if now.mode != "dialogue":
            res = _boundary(result, now, "after_press")
            return ActionResult(res.termination, res.reason, ("text_page_recorded",) + res.outcomes, res.frames,
                                press.inputs, before, now, text_pages=(page,), issues=tuple(issues))
        if _dialogue_lines(now) != page.lines:
            return result("completed", "page_advanced", ("text_page_recorded", "text_changed"), now, [page],
                          press.inputs, issues)
        if runner.frame_count - pressed_at >= INSPECT_MAX_FRAMES:
            return result("no_progress", "a_ignored", ("text_page_recorded",), now, [page], press.inputs,
                          issues + ["a_ignored"])
        runner.wait(1)


def _boundary(result, now: Observation, when: str) -> ActionResult:
    """Dialogue left the screen: classify what replaced it."""
    if now.mode == "overworld":
        term, reason = ("completed", "dialogue_closed") if when == "after_press" else ("interrupted", "dialogue_closed")
        return result(term, reason, ("dialogue_closed",), now)
    if now.mode in ("choice", "menu", "naming", "battle", "transition"):
        res = result("interrupted", f"{now.mode}_appeared", (f"{now.mode}_appeared",), now)
        return replace(res, choice=visible_choice(now)) if now.mode in ("choice", "menu") else res
    return result("uncertain", "mode_unknown", (), now, issues=("mode_unknown",))


@dataclass(frozen=True)
class VisibleChoice:
    options: tuple[str, ...]
    selected: int | None  # None = no ▶ visible; never assumed to be the first option
    box: tuple[int, int]  # (top, left) of the menu box on screen


def visible_choice(obs: Observation) -> VisibleChoice | None:
    menus = obs.screen.menus if obs.screen else ()
    if len(menus) != 1:
        return None
    m = menus[0]
    return VisibleChoice(m.options, m.selected, (m.top, m.left))


# Menus (D-012). Nothing visible marks when a menu starts reading input: measured 1 frame
# after ▶ appears (starter YES/NO) and 2 frames (nickname YES/NO), sometimes while ▶ is
# already drawn. Ready = ▶ drawn and the menu unchanged for MENU_SETTLE_FRAMES.
MENU_SETTLE_FRAMES = 4
CURSOR_READY_MAX_FRAMES = 120
CURSOR_MOVE_MAX_FRAMES = 20
CONFIRM_MAX_FRAMES = 60
MAX_CURSOR_MOVES = 12


def _menu_box(obs: Observation, at: tuple[int, int]):
    return next((m for m in obs.screen.menus if (m.top, m.left) == at), None) if obs.screen else None


def _wait_cursor_ready(runner: Runner, at: tuple[int, int]):
    """Poll until the menu at `at` shows ▶ drawn and has been unchanged for MENU_SETTLE_FRAMES."""
    start, last, since = runner.frame_count, None, runner.frame_count
    while True:
        obs = observe(runner)
        box = _menu_box(obs, at)
        if box is None:
            return obs, None
        if box != last:
            last, since = box, runner.frame_count
        drawn = box.cursor_row is not None and cell_drawn(runner.capture().frame, box.cursor_row, box.left + 1)
        if drawn and runner.frame_count - since >= MENU_SETTLE_FRAMES:
            return obs, box
        if runner.frame_count - start >= CURSOR_READY_MAX_FRAMES:
            return obs, box
        runner.wait(1)


def select_visible_option(runner: Runner, label: str, *, epoch: int) -> ActionResult:
    """Move ▶ to the visible option `label` (verifying every move), then press A once.

    Confirms only when ▶ is seen on the target. Never assumes a default selection.
    """
    if epoch != runner.epoch:
        return _rejected("stale_epoch")
    before = observe(runner)
    if before.mode not in ("choice", "menu"):
        return _rejected(f"precondition_mode_{before.mode}", before)
    matches = [(m, i) for m in before.screen.menus for i, opt in enumerate(m.options) if opt == label]
    if len(matches) != 1:
        return _rejected("label_not_visible" if not matches else "label_ambiguous", before)
    menu, target = matches[0]
    if menu.inline_cursor:
        return _rejected("inline_cursor_unsupported", before)
    at = (menu.top, menu.left)
    start, inputs = runner.frame_count, []

    def result(term, reason, outcomes, after, issues=()):
        return ActionResult(term, reason, outcomes, runner.frame_count - start, tuple(inputs), before, after,
                            choice=visible_choice(after) if after else None, issues=tuple(issues))

    for _ in range(MAX_CURSOR_MOVES + 1):
        obs, box = _wait_cursor_ready(runner, at)
        if box is None:
            return result("uncertain", "menu_disappeared", (), obs)
        if box.selected is None:
            return result("uncertain", "cursor_not_visible", (), obs)
        if box.selected == target:
            inputs.append("a")
            runner.press("a", hold_frames=A_TAP_FRAMES, release_frames=1, epoch=epoch)
            return _inspect_confirm(runner, at, box, result)
        (_, tl, tc), (_, sl, sc) = box.cells[target], box.cells[box.selected]
        button = ("down" if tl > sl else "up") if tl != sl else ("right" if tc > sc else "left")
        inputs.append(button)
        runner.press(button, hold_frames=A_TAP_FRAMES, release_frames=1, epoch=epoch)
        if not _cursor_moved(runner, at, box.selected):
            return result("no_progress", "cursor_not_moving", (), observe(runner))
    return result("budget_exhausted", "max_cursor_moves", (), observe(runner))


def _cursor_moved(runner: Runner, at: tuple[int, int], was: int) -> bool:
    start = runner.frame_count
    while runner.frame_count - start < CURSOR_MOVE_MAX_FRAMES:
        box = _menu_box(observe(runner), at)
        if box is None or box.selected != was:
            return True
        runner.wait(1)
    return False


def _inspect_confirm(runner: Runner, at, box, result) -> ActionResult:
    start = runner.frame_count
    while True:
        now = observe(runner)
        current = _menu_box(now, at)
        if current is None or current.options != box.options:
            return result("completed", "option_confirmed", ("option_confirmed",), now)
        if runner.frame_count - start >= CONFIRM_MAX_FRAMES:
            return result("no_progress", "a_ignored", (), now, issues=("a_ignored",))
        runner.wait(1)


TALK_MAX_FRAMES = 60  # A -> text box drawn (a person first turns to face you)


def press_a_to_talk(runner: Runner, *, epoch: int) -> ActionResult:
    """Press A once in the overworld and report whether a text box (or menu) opened."""
    if epoch != runner.epoch:
        return _rejected("stale_epoch")
    before = observe(runner)
    if before.mode != "overworld":
        return _rejected(f"precondition_mode_{before.mode}", before)
    start = runner.frame_count
    press = runner.press("a", hold_frames=A_TAP_FRAMES, release_frames=1, epoch=epoch)
    while True:
        now = observe(runner)
        if now.mode not in ("overworld", "transition"):
            return ActionResult("completed", f"{now.mode}_appeared", (f"{now.mode}_appeared",),
                                runner.frame_count - start, press.inputs, before, now)
        if runner.frame_count - start >= TALK_MAX_FRAMES:
            return ActionResult("no_progress", "nothing_happened", (), runner.frame_count - start, press.inputs,
                                before, now)
        runner.wait(1)


NAME_MAX = 10  # letters the naming screen takes
NAME_ROW = 2  # screen row where the typed letters appear (above "NICKNAME?" / "YOUR NAME?")
KEY_PRESSES_MAX = 16  # cursor moves per letter (the grid is 9 x 5)
KEY_WAIT_FRAMES = 20  # a press -> the cursor or the typed letters drawn
NAMING_DONE_MAX_FRAMES = 120  # START -> the naming screen closes


def _keyboard(obs: Observation):
    return next((b for b in obs.screen.boxes if b.is_keyboard), None) if obs.screen else None


def _typed(obs: Observation) -> str:
    return next((ln.text.strip() for ln in obs.screen.free_text if ln.row == NAME_ROW), "")


def _keys(box) -> dict[str, tuple[int, int]]:
    """Letter -> (row, column) of the letter on the keyboard grid (rows of single letters only)."""
    out = {}
    for ln in box.lines:
        if all(len(t) == 1 for t in ln.text.split()):
            for i, ch in enumerate(ln.text):
                if ch.isalpha():
                    out[ch] = (ln.row, box.left + 1 + i)
    return out


def _press_until(runner: Runner, button: str, changed, epoch: int) -> Observation | None:
    """Press `button` once and wait until `changed(observation)`; None if nothing changed in KEY_WAIT_FRAMES."""
    runner.press(button, A_TAP_FRAMES, MENU_SETTLE_FRAMES, epoch=epoch)
    for _ in range(KEY_WAIT_FRAMES // 2):
        now = observe(runner)
        if changed(now):
            return now
        runner.wait(2, epoch=epoch)
    return None


def type_name(runner: Runner, name: str, *, epoch: int) -> ActionResult:
    """On the naming keyboard: delete what is typed, type `name` (capital letters A-Z) letter by letter, moving ▶ with
    the arrows and checking each move and each letter on screen, then START to finish. Never types blind."""
    if epoch != runner.epoch:
        return _rejected("stale_epoch")
    before = observe(runner)
    box = _keyboard(before)
    if box is None:
        return _rejected(f"precondition_mode_{before.mode}", before)
    if not name or len(name) > NAME_MAX or not all("A" <= c <= "Z" for c in name):
        return _rejected("name_not_capital_letters", before)
    start, inputs, now = runner.frame_count, [], before

    def result(term, reason, after):
        return ActionResult(term, reason, (), runner.frame_count - start, tuple(inputs), before, after)

    def cursor(obs):
        kb = _keyboard(obs)
        return (kb.cursor_row, kb.cursor_col + 1) if kb and kb.cursor_row is not None and kb.cursor_col is not None else None

    for _ in range(NAME_MAX):  # delete letters typed earlier
        if not _typed(now):
            break
        was = _typed(now)
        inputs.append("b")
        now = _press_until(runner, "b", lambda o: _typed(o) != was, epoch)
        if now is None:
            return result("uncertain", "delete_not_seen", observe(runner))
    keys = _keys(box)
    for k, ch in enumerate(name):
        target = keys[ch]
        for _ in range(KEY_PRESSES_MAX):
            at = cursor(now)
            if at is None:
                return result("uncertain", "cursor_not_visible", now)
            if at == target:
                break
            d = ("up" if target[0] < at[0] else "down") if target[0] != at[0] else ("left" if target[1] < at[1] else "right")
            inputs.append(d)
            moved = _press_until(runner, d, lambda o: cursor(o) != at, epoch)
            if moved is None:
                return result("uncertain", "cursor_did_not_move", observe(runner))
            now = moved
        else:
            return result("budget_exhausted", "letter_not_reached", now)
        inputs.append("a")
        typed = _press_until(runner, "a", lambda o: _typed(o) == name[:k + 1], epoch)
        if typed is None:
            return result("uncertain", "letter_not_seen", observe(runner))
        now = typed
    runner.press("start", A_TAP_FRAMES, MENU_SETTLE_FRAMES, epoch=epoch)
    inputs.append("start")
    for _ in range(NAMING_DONE_MAX_FRAMES // 4):
        now = observe(runner)
        if now.mode != "naming":
            return result("completed", "name_entered", now)
        runner.wait(4, epoch=epoch)
    return result("uncertain", "naming_screen_still_open", now)
