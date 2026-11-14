"""Coordinator skeleton: observe -> offer legal options -> model chooses -> validate -> execute.

One `choose` call per decision over a small legal option list. In the overworld the
options include multi-step skills (explore a direction, take a known warp), so the
model is not consulted per tile. Planning (`plan` role) arrives later.
The model's reply is a proposal; the coordinator validates it and the controller
rejects anything from a stale epoch.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pokemon_agent import controller, navigation
from pokemon_agent.environment import Observation, observe
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.models import CallBudgetExhausted, ModelError, Models, SpendRefused
from pokemon_agent.runlog import RunLog
from pokemon_agent.runner import Runner

GOAL = "Play and beat Pokémon Blue"
WAIT_FRAMES = 30
PRESS_HOLD, PRESS_RELEASE = 2, 4
MAX_CONSECUTIVE_MODEL_ERRORS = 3
HISTORY = 6

DIRECTED_LABEL = "TARGETED-AUTONOMY-TEST"  # the only episode type allowed a goal other than GOAL


def system_prompt(goal: str) -> str:
    return (f"You are playing Pokémon Blue on a Game Boy. Your goal: {goal}. "
            "Each turn you see what is on screen and a numbered list of legal actions. "
            "Reply with only the number of the action you choose.")


@dataclass(frozen=True)
class Option:
    kind: str  # explore | warp | step | advance | select | press | wait
    arg: str = ""
    target: tuple = ()  # warp: (x, y, direction, to_map)

    @property
    def label(self) -> str:
        if self.kind == "warp":
            x, y, d, to_map = self.target
            return f"take known exit at x {x}, y {y} going {d} (leads to map {to_map})"
        if self.kind == "explore":
            return f"explore {self.arg} (walk toward unexplored area)"
        return f"{self.kind} {self.arg}".strip()


def legal_options(obs: Observation, memory: SpatialMemory | None = None) -> list[Option]:
    if obs.mode == "overworld":
        opts = []
        if memory is not None and obs.nav.status == "current":
            here = (obs.nav.x, obs.nav.y)
            memory.note_position(obs.nav)
            opts += [Option("explore", d) for d in controller.DIRECTIONS
                     if memory.frontier(obs.nav.map_id, here, d) is not None]
            reach = memory.reachable(obs.nav.map_id, here)
            for (x, y, d), (to_map, _, _) in sorted(memory.map(obs.nav.map_id).warps.items()):
                if (x, y) in reach:
                    opts.append(Option("warp", target=(x, y, d, to_map)))
        return opts + [Option("step", d) for d in controller.DIRECTIONS] + [Option("press", "a"), Option("press", "start")]
    if obs.mode == "dialogue":
        return [Option("advance")]
    if obs.mode in ("choice", "menu"):
        labels = [o for m in obs.screen.menus if not m.inline_cursor for o in m.options]
        return [Option("select", label) for label in labels] + [Option("press", "b")]
    return [Option("press", "a"), Option("press", "b"), Option("wait")]


def describe(obs: Observation, history: list[str], memory: SpatialMemory | None = None) -> str:
    n = obs.nav
    parts = [f"Mode: {obs.mode}"]
    if n.status != "unavailable":
        parts.append(f"Position: map {n.map_id}, x {n.x}, y {n.y}, facing {n.facing} ({n.status})")
    if memory is not None and obs.mode == "overworld" and n.status == "current":
        parts.append("Known map (@ you, . walked, ? unexplored edge, W exit, # failed move):\n"
                     + memory.ascii(n.map_id, (n.x, n.y)))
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


@dataclass(frozen=True)
class Outcome:
    """What one chosen option did (a controller action or a whole skill)."""

    termination: str
    reason: str
    frames: int
    inputs: tuple[str, ...]
    steps: int = 0
    map_changes: int = 0
    pages: tuple[str, ...] = ()


def _from_action(res: controller.ActionResult) -> Outcome:
    return Outcome(res.termination, res.reason, res.frames, tuple(res.inputs),
                   int(res.reason == "position_changed"), int("map_changed" in res.outcomes),
                   tuple(" / ".join(p.lines) for p in res.text_pages))


def execute(runner: Runner, option: Option, epoch: int, memory: SpatialMemory | None = None) -> Outcome:
    if epoch != runner.epoch:
        return Outcome("rejected", "stale_epoch", 0, ())
    if option.kind in ("explore", "warp"):
        if option.kind == "explore":
            sk = navigation.explore(runner, memory, option.arg)
        else:
            x, y, d, _ = option.target
            sk = navigation.take_warp(runner, memory, observe(runner).nav.map_id, (x, y), d)
        return Outcome(sk.status, sk.reason, sum(a.frames for a in sk.actions),
                       tuple(i for a in sk.actions for i in a.inputs), sk.steps,
                       sum("map_changed" in a.outcomes for a in sk.actions))
    return _from_action(_execute_action(runner, option, epoch, memory))


def _execute_action(runner: Runner, option: Option, epoch: int, memory) -> controller.ActionResult:
    if option.kind == "step":
        res = controller.step(runner, option.arg, epoch=epoch)
        if memory is not None:
            memory.record_step(option.arg, res)
        return res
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


def choose(models: Models, log: RunLog, obs: Observation, options: list[Option], history: list[str],
           memory: SpatialMemory | None = None, goal: str = GOAL, step: int = 0, observers=()) -> int | None:
    """Ask the `choose` role; one retry on a malformed reply. Returns an index or None."""
    numbered = "\n".join(f"{i + 1}. {o.label}" for i, o in enumerate(options))
    context = describe(obs, history, memory)
    messages = [{"role": "system", "content": system_prompt(goal)},
                {"role": "user", "content": f"{context}\n\nActions:\n{numbered}"}]
    for ob in observers:
        ob.thinking(step, obs.mode, context, [o.label for o in options], models.model_for("choose")[1])
    for attempt in (1, 2):
        text, usage = models.call("choose", messages, max_tokens=20)
        log.count("model_calls")
        log.count("model_tokens", (usage.prompt_tokens or 0) + (usage.completion_tokens or 0))
        log.event("model_call", **usage.__dict__)
        idx = parse_choice(text, len(options))
        for ob in observers:
            ob.chose(step, text, options[idx].label if idx is not None else None, usage)
        if idx is not None:
            return idx
        log.count("invalid_replies")
        log.event("invalid_reply", attempt=attempt, detail=text[:200])
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": f"Reply with only a number from 1 to {len(options)}."}]
    return None


def run_episode(runner: Runner, models: Models, log: RunLog, max_actions: int,
                memory: SpatialMemory | None = None, goal: str = GOAL, observers=()) -> dict:
    memory = memory if memory is not None else SpatialMemory()
    history: list[str] = []
    model_errors = 0
    for n in range(1, max_actions + 1):
        obs = observe(runner)
        options = legal_options(obs, memory)
        try:
            idx = choose(models, log, obs, options, history, memory, goal, n, observers) if len(options) > 1 else 0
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

        res = execute(runner, option, obs.ref[0], memory)
        log.count("actions_attempted")
        log.count("frames", res.frames)
        log.count("steps_confirmed", res.steps)
        log.count("map_transitions", res.map_changes)
        if res.termination == "rejected":
            log.count("rejected")
        log.event("action", mode=obs.mode, action=option.label, termination=res.termination, reason=res.reason,
                  frames=res.frames, inputs=len(res.inputs), steps=res.steps, pages=list(res.pages))
        history.append(f"{option.label} -> {res.reason}" + (f" ({res.steps} steps)" if res.steps else "")
                       + (f" [{res.pages[0]}]" if res.pages else ""))
        for ob in observers:
            ob.outcome(n, option.label, history[-1].split(" -> ", 1)[1], dict(log.counters))
        if res.termination == "emulator_stopped":
            return log.close("stopped", "emulator_stopped")
    return log.close("budget_exhausted", "max_actions")
