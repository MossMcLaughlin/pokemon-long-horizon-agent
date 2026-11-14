"""Coordinator skeleton: observe -> offer legal options -> model chooses -> validate -> execute.

M04a scope: one `choose` call per action over a small legal option list. Memory,
navigation and planning arrive in M04b+ (the planner must not be called per tile).
The model's reply is a proposal; the coordinator validates it and the controller
rejects anything from a stale epoch.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pokemon_agent import controller
from pokemon_agent.environment import Observation, observe
from pokemon_agent.models import CallBudgetExhausted, ModelError, Models, SpendRefused
from pokemon_agent.runlog import RunLog
from pokemon_agent.runner import Runner

GOAL = "Play and beat Pokémon Blue"
WAIT_FRAMES = 30
PRESS_HOLD, PRESS_RELEASE = 2, 4
MAX_CONSECUTIVE_MODEL_ERRORS = 3
HISTORY = 6

SYSTEM_PROMPT = (
    f"You are playing Pokémon Blue on a Game Boy. Your goal: {GOAL}. "
    "Each turn you see what is on screen and a numbered list of legal actions. "
    "Reply with only the number of the action you choose."
)


@dataclass(frozen=True)
class Option:
    kind: str  # step | advance | select | press | wait
    arg: str = ""

    @property
    def label(self) -> str:
        return f"{self.kind} {self.arg}".strip()


def legal_options(obs: Observation) -> list[Option]:
    if obs.mode == "overworld":
        return [Option("step", d) for d in controller.DIRECTIONS] + [Option("press", "a"), Option("press", "start")]
    if obs.mode == "dialogue":
        return [Option("advance")]
    if obs.mode in ("choice", "menu"):
        labels = [o for m in obs.screen.menus if not m.inline_cursor for o in m.options]
        return [Option("select", label) for label in labels] + [Option("press", "b")]
    return [Option("press", "a"), Option("press", "b"), Option("wait")]


def describe(obs: Observation, history: list[str]) -> str:
    n = obs.nav
    parts = [f"Mode: {obs.mode}"]
    if n.status != "unavailable":
        parts.append(f"Position: map {n.map_id}, x {n.x}, y {n.y}, facing {n.facing} ({n.status})")
    s = obs.screen
    if s and s.dialogue:
        parts.append("Text box: " + " / ".join(ln.text.strip() for ln in s.dialogue.lines))
    if s:
        for m in s.menus:
            sel = m.options[m.selected] if m.selected is not None else "unknown"
            parts.append(f"Menu: {', '.join(m.options)} (cursor on: {sel})")
        if s.free_text:
            parts.append("Other text: " + " / ".join(ln.text for ln in s.free_text))
    if history:
        parts.append("Recent actions:\n" + "\n".join(history[-HISTORY:]))
    return "\n".join(parts)


def parse_choice(reply: str, n: int) -> int | None:
    m = re.search(r"\d+", reply or "")
    if not m:
        return None
    k = int(m.group())
    return k - 1 if 1 <= k <= n else None


def execute(runner: Runner, option: Option, epoch: int) -> controller.ActionResult:
    if option.kind == "step":
        return controller.step(runner, option.arg, epoch=epoch)
    if option.kind == "advance":
        return controller.advance_one_page(runner, epoch=epoch)
    if option.kind == "select":
        return controller.select_visible_option(runner, option.arg, epoch=epoch)
    if option.kind == "press":
        r = runner.press(option.arg, PRESS_HOLD, PRESS_RELEASE, epoch=epoch)
    else:
        r = runner.wait(WAIT_FRAMES, epoch=epoch)
    term = "rejected" if r.rejected else "emulator_stopped" if r.stopped else "completed"
    return controller.ActionResult(term, "stale_epoch" if r.rejected else option.kind, (), r.frames, r.inputs,
                                   None, None)


def choose(models: Models, log: RunLog, obs: Observation, options: list[Option], history: list[str]) -> int | None:
    """Ask the `choose` role; one retry on a malformed reply. Returns an index or None."""
    numbered = "\n".join(f"{i + 1}. {o.label}" for i, o in enumerate(options))
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"{describe(obs, history)}\n\nActions:\n{numbered}"}]
    for attempt in (1, 2):
        text, usage = models.call("choose", messages, max_tokens=20)
        log.count("model_calls")
        log.count("model_tokens", (usage.prompt_tokens or 0) + (usage.completion_tokens or 0))
        log.event("model_call", **usage.__dict__)
        idx = parse_choice(text, len(options))
        if idx is not None:
            return idx
        log.count("invalid_replies")
        log.event("invalid_reply", attempt=attempt, detail=text[:200])
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": f"Reply with only a number from 1 to {len(options)}."}]
    return None


def run_episode(runner: Runner, models: Models, log: RunLog, max_actions: int) -> dict:
    history: list[str] = []
    model_errors = 0
    for _ in range(max_actions):
        obs = observe(runner)
        options = legal_options(obs)
        try:
            idx = choose(models, log, obs, options, history) if len(options) > 1 else 0
            model_errors = 0
        except (SpendRefused, CallBudgetExhausted) as e:
            log.event("error", detail=str(e))
            return log.close("stopped", type(e).__name__)
        except ModelError as e:
            model_errors += 1
            log.count("model_errors")
            log.event("model_error", detail=str(e))
            if model_errors >= MAX_CONSECUTIVE_MODEL_ERRORS:
                return log.close("stopped", "model_errors")
            continue  # no game input was sent for this decision
        if idx is None:
            log.count("recoveries")
            option = Option("wait")
        else:
            option = options[idx]

        res = execute(runner, option, obs.ref[0])
        log.count("actions_attempted")
        log.count("frames", res.frames)
        if res.reason == "position_changed":
            log.count("steps_confirmed")
        if "map_changed" in res.outcomes:
            log.count("map_transitions")
        if res.termination == "rejected":
            log.count("rejected")
        pages = [" / ".join(p.lines) for p in res.text_pages]
        log.event("action", mode=obs.mode, action=option.label, termination=res.termination, reason=res.reason,
                  frames=res.frames, inputs=list(res.inputs), pages=pages)
        history.append(f"{option.label} -> {res.reason}" + (f" [{pages[0]}]" if pages else ""))
        if res.termination == "emulator_stopped":
            return log.close("stopped", "emulator_stopped")
    return log.close("budget_exhausted", "max_actions")
