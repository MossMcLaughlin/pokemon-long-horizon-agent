"""Coordinator skeleton: observe -> offer legal options -> model chooses -> validate -> execute.

One `choose` call per decision over a small legal option list. In the overworld the
options include multi-step skills (explore a direction, take a known warp), so the
model is not consulted per tile. Planning (`plan` role) arrives later.
The model's reply is a proposal; the coordinator validates it and the controller
rejects anything from a stale epoch.
"""

from __future__ import annotations

import copy
import re
from collections import Counter
from dataclasses import dataclass, field

from pokemon_agent import controller, navigation
from pokemon_agent.environment import Observation, observe
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.models import CallBudgetExhausted, ModelError, Models, SpendRefused, image_part
from pokemon_agent.rom_profile import read_party_count
from pokemon_agent.runlog import RunLog
from pokemon_agent.runner import Runner

GOAL = "Play and beat Pokémon Blue"
WAIT_FRAMES = 30
PRESS_HOLD, PRESS_RELEASE = 2, 4
MAX_CONSECUTIVE_MODEL_ERRORS = 3
HISTORY = 6
REPEAT_LIMIT = 2  # progress monitor: withhold an option after this many picks from the same spot

DIRECTED_LABEL = "TARGETED-AUTONOMY-TEST"  # the only episode type allowed a goal other than GOAL


def system_prompt(goal: str) -> str:
    return (f"You are playing Pokémon Blue on a Game Boy. Your goal: {goal}. "
            "Each turn you get a screenshot of the Game Boy screen (when available), a text summary, "
            "and a numbered list of legal actions. Map numbers are arbitrary ids: a new map number "
            "can be another room of the same building. First write one short sentence about what "
            "would make progress toward the goal, then on a new line write ANSWER: followed by the "
            "number of the action you choose. If the screen shows a lasting achievement toward the goal "
            "(something obtained, won or completed), add a last line MILESTONE: followed by a few words "
            "saying what it is.")


@dataclass(frozen=True)
class Option:
    kind: str  # explore | warp | step | advance | select | press | wait
    arg: str = ""
    target: tuple = ()  # warp: (x, y, direction, to_map)
    note: str = ""  # facts shown to the model, e.g. counts; not part of the option's identity

    @property
    def label(self) -> str:
        if self.kind == "warp":
            x, y, d, to_map = self.target
            text = f"take known exit at x {x}, y {y} going {d} (leads to map {to_map})"
        elif self.kind == "explore":
            text = f"explore {self.arg}"
        else:
            text = f"{self.kind} {self.arg}".strip()
        return f"{text} {self.note}".rstrip()

    @property
    def key(self) -> tuple:
        return (self.kind, self.arg, self.target)


def legal_options(obs: Observation, memory: SpatialMemory | None = None, start_map: int | None = None) -> list[Option]:
    if obs.mode == "overworld":
        opts = []
        if memory is not None and obs.nav.status == "current":
            here = (obs.nav.x, obs.nav.y)
            memory.note_position(obs.nav)
            leads = memory.leads(obs.nav.map_id, here)
            for d in controller.DIRECTIONS:
                if memory.frontier(obs.nav.map_id, here, d) is not None:
                    k = sum(ld.direction == d for ld in leads)
                    opts.append(Option("explore", d, note=f"({k} untried edges facing {d}; also tries edges along the way)"))
            reach = memory.reachable(obs.nav.map_id, here)
            for (x, y, d), (to_map, _, _) in sorted(memory.map(obs.nav.map_id).warps.items()):
                if (x, y) in reach:
                    dest = memory.map(to_map)
                    facts = [f"{len(dest.visited)} cells already walked", f"entered {dest.arrivals} times"]
                    if to_map == start_map:
                        facts.insert(0, "where this run started")
                    opts.append(Option("warp", target=(x, y, d, to_map), note=f"(map {to_map}: {'; '.join(facts)})"))
        return opts + [Option("step", d) for d in controller.DIRECTIONS] + [Option("press", "a"), Option("press", "start")]
    if obs.mode == "dialogue":
        return [Option("advance")]
    if obs.mode in ("choice", "menu"):
        labels = [o for m in obs.screen.menus if not m.inline_cursor for o in m.options]
        return [Option("select", label) for label in labels] + [Option("press", "b")]
    return [Option("press", "a"), Option("press", "b"), Option("wait")]


def describe(obs: Observation, history: list[str], memory: SpatialMemory | None = None,
             withheld: list[str] = ()) -> str:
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
    if withheld:
        parts.append(f"Not offered (already chosen {REPEAT_LIMIT} times here, exits per map, without "
                     "getting anywhere new): " + "; ".join(withheld))
    return "\n".join(parts)


def parse_choice(reply: str, n: int) -> int | None:
    """`ANSWER: <n>` anywhere, or a reply that is just a number."""
    m = re.search(r"ANSWER:\s*(\d+)", reply or "", re.IGNORECASE) or re.fullmatch(r"\s*(\d+)\s*\.?\s*", reply or "")
    if not m:
        return None
    k = int(m.group(1))
    return k - 1 if 1 <= k <= n else None


def parse_milestone(reply: str) -> str | None:
    m = re.search(r"MILESTONE:\s*(.+)", reply or "", re.IGNORECASE)
    return m.group(1).strip()[:80] or None if m else None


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


def build_messages(context: str, options: list[Option], goal: str, frame=None) -> list[dict]:
    """The exact `choose` request: system prompt, then text (+ screenshot when given)."""
    numbered = "\n".join(f"{i + 1}. {o.label}" for i, o in enumerate(options))
    text = f"{context}\n\nActions:\n{numbered}"
    content = [{"type": "text", "text": text}, image_part(frame)] if frame is not None else text
    return [{"role": "system", "content": system_prompt(goal)}, {"role": "user", "content": content}]


def choose(models: Models, log: RunLog, obs: Observation, options: list[Option], history: list[str],
           memory: SpatialMemory | None = None, goal: str = GOAL, step: int = 0, observers=(),
           withheld: list[str] = (), frame=None) -> tuple[int | None, str]:
    """Ask the `choose` role; one retry on a malformed reply. Returns (index or None, last reply).

    With `vision = true` on the role, the current screenshot is attached (allowed by A2).
    """
    context = describe(obs, history, memory, withheld)
    messages = build_messages(context, options, goal, frame if models.config["roles"]["choose"].get("vision") else None)
    for ob in observers:
        ob.thinking(step, obs.mode, context, [o.label for o in options], models.model_for("choose")[1])
    for attempt in (1, 2):
        reply, usage = models.call("choose", messages, max_tokens=20)
        log.count("model_calls")
        log.count("model_tokens", (usage.prompt_tokens or 0) + (usage.completion_tokens or 0))
        log.event("model_call", reply=reply[:300], **usage.__dict__)
        idx = parse_choice(reply, len(options))
        for ob in observers:
            ob.chose(step, reply, options[idx].label if idx is not None else None, usage)
        if idx is not None:
            return idx, reply
        log.count("invalid_replies")
        log.event("invalid_reply", attempt=attempt, detail=reply[:200])
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": f"End your reply with ANSWER: and a number from 1 to {len(options)}."}]
    return None, reply


@dataclass
class AgentState:
    """Everything the agent carries between decisions; saved in checkpoints as agent.json."""

    goal: str = GOAL
    memory: SpatialMemory = field(default_factory=SpatialMemory)
    history: list[str] = field(default_factory=list)
    picks: Counter = field(default_factory=Counter)  # progress monitor: (spot, option key) -> times chosen
    start_map: int | None = None
    decisions: int = 0
    milestones: list[dict] = field(default_factory=list)  # recorded candidates (deduplicated)
    party_verified: int | None = None  # party count at the last confirmed milestone (or start)

    def to_dict(self) -> dict:
        return {"goal": self.goal, "memory": self.memory.to_dict(), "history": list(self.history),
                "picks": [[list(k), n] for k, n in self.picks.items()], "start_map": self.start_map,
                "decisions": self.decisions, "milestones": copy.deepcopy(self.milestones), "party_verified": self.party_verified}

    @classmethod
    def from_dict(cls, d: dict) -> AgentState:
        return cls(d["goal"], SpatialMemory.from_dict(d["memory"]), list(d["history"]),
                   Counter({_tuples(k): n for k, n in d["picks"]}), d["start_map"], d["decisions"],
                   d.get("milestones", []), d.get("party_verified"))


def _tuples(v):
    return tuple(_tuples(x) for x in v) if isinstance(v, list) else v


def note_milestone(runner: Runner, log: RunLog, state: AgentState, obs: Observation, text: str, n: int,
                   on_checkpoint=None) -> dict | None:
    """Record a model-proposed milestone. `confirmed` only when an allowed read substantiates
    it (party grew since the last confirmed milestone), otherwise `pending_review`. A repeat of
    an earlier claim's wording is a duplicate unless it can now be confirmed. Called between actions, so `on_checkpoint(tag)` may save a checkpoint."""
    log.count("milestone_candidates")
    norm = " ".join(text.lower().split())
    party = read_party_count(runner)
    verifiable = party is not None and state.party_verified is not None and party > state.party_verified
    if not verifiable and any(m["norm"] == norm for m in state.milestones):
        log.count("milestone_duplicates")  # same claim, nothing new to verify
        return None
    status, verified_by = "pending_review", None
    if verifiable:
        status, verified_by = "confirmed", f"party count {state.party_verified} -> {party}"
        state.party_verified = party
    screen_text = [ln.text.strip() for ln in obs.screen.dialogue.lines] if obs.screen and obs.screen.dialogue else []
    rec = {"decision": n, "text": text, "norm": norm, "status": status, "verified_by": verified_by,
           "evidence": {"observation_ref": list(obs.ref), "mode": obs.mode, "map_id": obs.nav.map_id,
                        "x": obs.nav.x, "y": obs.nav.y, "screen_text": screen_text,
                        "recent_actions": state.history[-3:]}}
    state.milestones.append(rec)
    log.count("milestones_confirmed" if status == "confirmed" else "milestones_pending")
    if on_checkpoint is not None:
        try:
            rec = rec | {"checkpoint": str(on_checkpoint(f"m{len(state.milestones):02d}"))}
        except OSError as e:  # never claim a checkpoint that was not written
            rec = rec | {"checkpoint": None, "checkpoint_error": str(e)}
    log.milestone(rec)
    return rec


def _pick_key(spot: tuple, option: Option) -> tuple:
    """Exits count per map (a known exit is the same choice from any cell); others per exact spot."""
    return (spot[:2] if option.kind == "warp" else spot, option.key)


def run_episode(runner: Runner, models: Models, log: RunLog, max_actions: int,
                state: AgentState | None = None, goal: str | None = None, observers=(), on_checkpoint=None) -> dict:
    """Run up to `max_actions` decisions. `state` (new if None) is updated in place, so the
    caller can checkpoint it afterwards together with the emulator. `on_checkpoint(tag)` is
    called at a safe boundary when a new milestone candidate is recorded."""
    state = state if state is not None else AgentState()
    if goal is not None:
        state.goal = goal
    memory, history, picks = state.memory, state.history, state.picks
    if state.start_map is None:
        state.start_map = observe(runner).nav.map_id
    if state.party_verified is None:
        state.party_verified = read_party_count(runner)
    party_seen = read_party_count(runner)
    model_errors = 0
    for n in range(state.decisions + 1, state.decisions + max_actions + 1):
        obs = observe(runner)
        party = read_party_count(runner)
        if party != party_seen:  # for evaluation (did the agent notice?); not shown to the model
            log.event("party_count_changed", before=party_seen, after=party, decision=n)
            party_seen = party
        spot = (obs.mode, obs.nav.map_id, obs.nav.x, obs.nav.y)
        all_options = legal_options(obs, memory, state.start_map)
        options = all_options
        if obs.mode == "overworld":  # dialogue/menus legitimately repeat the same option in place
            options = [o for o in all_options if picks[_pick_key(spot, o)] < REPEAT_LIMIT] or all_options
        withheld = [o.label for o in all_options if o not in options]
        if withheld:
            log.count("options_withheld", len(withheld))
        try:
            idx, reply = (choose(models, log, obs, options, history, memory, state.goal, n, observers, withheld,
                                 runner.capture().frame) if len(options) > 1 else (0, ""))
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
        claim = parse_milestone(reply)
        if claim:  # before any input: this is a safe boundary for the checkpoint
            note_milestone(runner, log, state, obs, claim, n, on_checkpoint)
        if idx is None:
            log.count("recoveries")
            option = Option("wait")
        else:
            option = options[idx]

        picks[_pick_key(spot, option)] += 1
        state.decisions = n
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
