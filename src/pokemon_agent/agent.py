"""Coordinator: observe -> (plan when something changed) -> offer legal options -> choose -> validate -> execute.

One `choose` call per decision over a small legal option list. In the overworld the
options include multi-step skills (go to a visible cell, explore a direction, take a known
exit), so the model is not consulted per tile. Code keeps the factual memory (map links,
event journal, recent actions); the `plan` role (planner.py) keeps the chain of thought.
The model's reply is a proposal; the coordinator validates it and the controller
rejects anything from a stale epoch.
"""

from __future__ import annotations

import copy
import re
from collections import Counter
from dataclasses import dataclass, field

from pokemon_agent import controller, navigation, planner
from pokemon_agent.environment import Observation, observe
from pokemon_agent.memory import DELTAS, SpatialMemory
from pokemon_agent.models import CallBudgetExhausted, ModelError, Models, SpendRefused, image_part
from pokemon_agent.rom_profile import location, place_text, read_party_count
from pokemon_agent.runlog import RunLog
from pokemon_agent.runner import Runner
from pokemon_agent.screenshot import with_grid

GOAL = "Play and beat Pokémon Blue"
WAIT_FRAMES = 30
PRESS_HOLD, PRESS_RELEASE = 2, 4
MAX_CONSECUTIVE_MODEL_ERRORS = 3
HISTORY = 6
EVENTS_SHOWN = 8
NOTES_KEPT = 10
MAX_TALK_CHARS = 900
TALK_SHOWN_FOR = 12  # decisions the last conversation stays in the prompt
REPEAT_LIMIT = 2  # progress monitor: withhold an option after this many picks from the same spot

DIRECTED_LABEL = "TARGETED-AUTONOMY-TEST"  # the only episode type allowed a goal other than GOAL


def system_prompt(goal: str) -> str:
    return (f"You are playing Pokémon Blue on a Game Boy. Your goal: {goal}. "
            "Each turn you get a screenshot with a red coordinate grid (numbers on top are x, numbers on the "
            "left are y; you stand in the cell given by your Position), a text summary with your plan and "
            "memory, including a Screen grid that marks every visible cell as walkable, blocked, door/exit or "
            "person (trust it over your impression of the image), and a numbered list of legal actions. Prefer "
            "going straight to what you can see: if the door, stairs, person or path you want is on screen, "
            "answer GO x y with its cell (a remembered cell off screen is fine too). Going onto a door/exit (D) takes you to another map. "
            "To talk to a person or read a sign, answer TALK x y with its cell: you walk next to it, face it and "
            "press A in one action. "
            "Use explore only when nothing useful is visible. "
            "Map numbers are arbitrary ids: a new number can be another room of the same building. "
            "Write ONE short sentence (under 30 words) about what you see and what makes progress, then on a new line "
            "ANSWER: followed by an action number, or ANSWER: GO x y. Only if the screen text confirms a lasting "
            "achievement (something obtained, won or completed), add a last line MILESTONE: and a few words.")


@dataclass(frozen=True)
class Option:
    kind: str  # go | talk | explore | warp | step | advance | select | press | wait
    arg: str = ""
    target: tuple = ()  # warp: (x, y, direction, to_map); go, talk: (x, y)
    note: str = ""  # facts shown to the model, e.g. counts; not part of the option's identity

    @property
    def label(self) -> str:
        if self.kind == "go" and not self.target:
            text = "GO x y: walk straight to a cell you can see (answer ANSWER: GO x y)"
        elif self.kind == "go":
            text = f"go to x {self.target[0]}, y {self.target[1]}"
        elif self.kind == "talk":
            text = f"talk to the {self.arg} at x {self.target[0]}, y {self.target[1]} (walks next to it, faces it, presses A)"
        elif self.kind == "warp":
            x, y, d, to_map = self.target
            text = f"take known exit at x {x}, y {y} going {d} (leads to map {to_map})"
        elif self.kind == "explore":
            text = f"explore {self.arg} (walk that way, stops when a new door or person comes into view)"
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
            opts.append(Option("go"))
            if obs.screen_map is not None:
                opts += [Option("talk", look.split(",")[0], c) for c, look in sorted(obs.screen_map.looks.items())]
            visited = memory.map(obs.nav.map_id).visited
            for d in controller.DIRECTIONS:
                if (obs.screen_map.furthest(d) if obs.screen_map is not None
                        else memory.frontier(obs.nav.map_id, here, d)) is not None:
                    opts.append(Option("explore", d, note=_reach_note(visited, d)))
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
    if obs.mode == "battle":  # animations / HP bars between battle texts and menus: nothing to decide
        return [Option("wait")]
    return [Option("press", "a"), Option("press", "b"), Option("wait")]


PLACE_WORDS = ("route", "city", "town", "center", "mart", "gym", "lab", "forest", "cave", "house")
HEARD_PER_MAP = 3
HEARD_CHARS = 70


def _unconfirmed(note: str, said: list[str]) -> str:
    """Flag a guessed place name that no text heard on that map supports."""
    heard = " ".join(said).lower()
    bad = [w for w in PLACE_WORDS if re.search(rf"\b{w}\b", note, re.IGNORECASE) and w not in heard]
    return " (place name not seen in any text on this map: unconfirmed)" if bad else ""


def maps_summary(memory: SpatialMemory, start_map: int | None, notes: dict | None = None,
                 heard_on: dict | None = None, places: dict | None = None) -> str:
    """One line per known map: walked cells, the exits found from it, text heard there, the planner's guess."""
    lines = []
    for mid, m in memory.maps.items():
        exits = ", ".join(f"({x},{y}) {d} -> map {to}" for (x, y, d), (to, _, _) in sorted(m.warps.items()))
        tag = (f" {places[mid]}" if places and mid in places else "") + (" (start)" if mid == start_map else "")
        said = (heard_on or {}).get(mid, [])
        if notes and mid in notes:
            known = said + ([places[mid]] if places and mid in places else [])
            tag += f" [planner's guess: {notes[mid]}{_unconfirmed(notes[mid], known)}]"
        text = "; heard here: " + " | ".join(f'"{t}"' for t in said) if said else ""
        lines.append(f"map {mid}{tag}: {len(m.visited)} cells walked, entered {m.arrivals} times; "
                     f"exits: {exits or 'none found yet'}{text}")
    return "\n".join(lines)


def _reach_note(visited, direction: str) -> str:
    """How far the agent has walked `direction` on this map (novelty hint, from memory)."""
    if not visited:
        return ""
    axis, sign = {"up": (1, -1), "down": (1, 1), "left": (0, -1), "right": (0, 1)}[direction]
    edge = max(c[axis] * sign for c in visited) * sign
    return f"(never walked {direction} past {'xy'[axis]} {edge} on this map)"


def describe(obs: Observation, state: AgentState | None = None, withheld: list[str] = ()) -> str:
    """The text the models see: position, plan, memory (maps, events), screen text, recent actions."""
    n = obs.nav
    memory = state.memory if state else None
    parts = [f"Mode: {obs.mode}"]
    if n.status != "unavailable":
        parts.append(f"Position: map {n.map_id}, x {n.x}, y {n.y}, facing {n.facing}")
    if obs.place_text:
        parts.append(f"Location (as the Town Map names it): {obs.place_text}")
    if n.in_battle in ("wild", "trainer"):
        names = [ln.text for ln in obs.screen.free_text] if obs.screen else []
        enemy = [pct for row, pct in (obs.screen.hp_bars if obs.screen else ()) if row < 9]  # enemy bar is the top one
        parts.append(f"In a {n.in_battle} battle." + (f" On screen: {', '.join(names)}." if names else "")
                     + (f" Enemy HP bar about {enemy[0]}% full." if enemy else ""))
    if obs.party:
        parts.append("Your party:\n" + "\n".join(m.line() for m in obs.party))
    if state and state.arrived and state.arrived[0] == n.map_id:
        _, frm, at, x, y = state.arrived
        first = memory.map(n.map_id).arrivals <= 1
        parts.append(f"You came onto map {n.map_id} from map {frm} at decision {at}, arriving at x {x}, y {y}"
                     f" ({'first visit' if first else 'visited before'}). The exit you came through is right next to "
                     f"that cell and only leads back to map {frm}: going through it is not progress.")
    if state and state.plan:
        parts.append(f"Current plan (from the planner, decision {state.plan_at}):\n{state.plan}")
    if memory is not None and memory.maps:
        parts.append("Maps you know:\n" + maps_summary(memory, state.start_map, state.map_notes, state.heard_on,
                                                       state.places))
    if state and state.last_talk and (state.decisions - state.last_talk["to"]) <= TALK_SHOWN_FOR:
        t = state.last_talk
        again = f" You have now heard exactly this {t['times']} times." if t.get("times", 1) > 1 else ""
        parts.append(f"Last conversation (decisions {t['from']}-{t['to']}, map {t['map']}), every page in order:"
                     f"\n{t['text']}{again}")
    if state and state.talk:
        parts.append("Conversation so far: " + " / ".join(state.talk))
    if state and state.events:
        parts.append("Recent events:\n" + "\n".join(state.events[-EVENTS_SHOWN:]))
    if obs.screen_map is not None:
        parts.append("Screen (map cells you can see; @ you, . walkable, # blocked, D door/exit, P person):\n"
                     + obs.screen_map.text())
        if obs.screen_map.looks:
            parts.append("People and objects on screen: " + "; ".join(
                f"({x},{y}) {look}" for (x, y), look in sorted(obs.screen_map.looks.items())))
        used = door_targets(state, n.map_id) if state else {}
        back = state.arrived[1] if state and state.arrived and state.arrived[0] == n.map_id else None
        doors = [f"({x},{y}) " + (f"leads to map {used[(x, y)]}" + (" (you came out of it)" if used[(x, y)] == back else "")
                                  if (x, y) in used else "not used yet")
                 for x, y in obs.screen_map.doors() if (x, y) != (n.x, n.y)]
        if doors:
            parts.append("Doors/exits on screen: " + "; ".join(doors))
    s = obs.screen
    if s and s.dialogue:
        parts.append("Text box: " + " / ".join(ln.text.strip() for ln in s.dialogue.lines))
    if s:
        for m in s.menus:
            sel = m.options[m.selected] if m.selected is not None else "unknown"
            parts.append(f"Menu: {', '.join(m.options)} (cursor on: {sel})")
        if s.free_text:
            parts.append("Other text: " + " / ".join(ln.text for ln in s.free_text))
    if state and state.history:
        parts.append("Recent actions:\n" + "\n".join(state.history[-HISTORY:]))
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


def parse_go(reply: str, verb: str = "GO") -> tuple[int, int] | None:
    m = re.search(rf"ANSWER:\s*{verb}\b[^\d\n]*(\d+)[^\d\n]+(\d+)", reply or "", re.IGNORECASE)
    return (int(m.group(1)), int(m.group(2))) if m else None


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
    if option.kind in ("explore", "warp", "go", "talk"):
        if option.kind == "go":
            sk = navigation.go_to(runner, memory, option.target)
        elif option.kind == "talk":
            sk = navigation.talk_to(runner, memory, option.target)
        elif option.kind == "explore":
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
        for _ in range(2):  # the game ignores input for ~24 frames after a warp: retry once
            res = controller.step(runner, option.arg, epoch=epoch)
            if memory is not None:
                memory.record_step(option.arg, res)
            if res.reason != "input_ignored":
                break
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


def build_messages(context: str, options: list[Option], goal: str, image=None) -> list[dict]:
    """The exact `choose` request: system prompt, then text (+ screenshot with grid when given)."""
    numbered = "\n".join(f"{i + 1}. {o.label}" for i, o in enumerate(options))
    text = f"{context}\n\nActions:\n{numbered}"
    content = [{"type": "text", "text": text}, image_part(image)] if image is not None else text
    return [{"role": "system", "content": system_prompt(goal)}, {"role": "user", "content": content}]


def door_targets(state: AgentState, map_id: int) -> dict:
    """{door cell: target map} known from memory: exits walked through, and the door next to the
    cell you arrived on (you came out of it, so it leads back)."""
    out = {(x + DELTAS[d][0], y + DELTAS[d][1]): to for (x, y, d), (to, _, _) in state.memory.map(map_id).warps.items()}
    if state.arrived and state.arrived[0] == map_id:
        ax, ay = state.arrived[3], state.arrived[4]
        for dx, dy in ((0, 0), (0, -1), (0, 1), (-1, 0), (1, 0)):
            out.setdefault((ax + dx, ay + dy), state.arrived[1])
    return out


def grid_marks(state: AgentState | None, map_id: int, smap=None) -> dict:
    """Image labels: every visible door/exit "D", or ">N" when memory knows it leads to map N."""
    if smap is None:
        return {}
    targets = door_targets(state, map_id) if state is not None else {}
    return {c: f">{targets[c]}" if c in targets else "D" for c in smap.doors()}


def grid_image(runner: Runner, obs: Observation, state: AgentState | None = None):
    """Current frame with the coordinate grid and memory marks in the overworld; the plain frame elsewhere."""
    if obs.mode != "overworld" or obs.nav.status != "current":
        return runner.capture().frame
    import numpy as np

    return np.asarray(with_grid(runner.capture().frame, obs.nav.x, obs.nav.y,
                                grid_marks(state, obs.nav.map_id, obs.screen_map)))


def resolve(reply: str, options: list[Option], obs: Observation, marks: dict | None = None) -> tuple[Option | None, str]:
    """The option a reply names: `ANSWER: GO x y` (visible cell, overworld) or `ANSWER: n`.
    Returns (option, "") or (None, why it was refused) so the retry can say what was wrong."""
    talk = parse_go(reply, "TALK")
    if talk is not None:
        smap = obs.screen_map
        if not any(o.kind == "go" for o in options) or smap is None:
            return None, "TALK is not available here."
        if talk not in smap.cells or talk == (obs.nav.x, obs.nav.y):
            return None, f"x {talk[0]}, y {talk[1]} is not a cell you can see; TALK needs a visible cell with a person or sign."
        named = next((o for o in options if o.kind == "talk" and o.target == talk), None)
        return named or Option("talk", "thing" if smap.cells[talk] != "P" else "person", talk), ""
    go = parse_go(reply)
    if go is not None:
        here = (obs.nav.x, obs.nav.y)
        if not any(o.kind == "go" for o in options) or obs.nav.status != "current":
            return None, "GO is not available here."
        if go == here:
            return None, (f"You are already standing on x {go[0]}, y {go[1]}. If an exit is there, step through it "
                          "toward the edge (a step action), or pick another target.")
        if abs(go[0] - here[0]) + abs(go[1] - here[1]) > GO_MAX_DISTANCE:
            return None, f"x {go[0]}, y {go[1]} is too far; pick a cell within {GO_MAX_DISTANCE} steps."
        return Option("go", target=go), ""
    idx = parse_choice(reply, len(options))
    if idx is None:  # some models name the action instead of its number
        m = re.search(r"ANSWER:\s*(.+)", reply or "", re.IGNORECASE)
        named = [i for i, o in enumerate(options) if m and m.group(1).strip().lower().startswith(o.label.split(" (")[0].lower())]
        idx = named[0] if len(named) == 1 else None
    if idx is None:
        return None, "No valid ANSWER found."
    if options[idx].kind == "go" and not options[idx].target:
        return None, "Give the cell: ANSWER: GO x y."
    return options[idx], ""


def choose(models: Models, log: RunLog, obs: Observation, options: list[Option], state: AgentState,
           step: int = 0, observers=(), withheld: list[str] = (), image=None) -> tuple[Option | None, str]:
    """Ask the `choose` role; one retry on a malformed reply. Returns (option or None, last reply).

    With `vision = true` on the role, the screenshot with grid is attached (allowed by A2).
    """
    context = describe(obs, state, withheld)
    messages = build_messages(context, options, state.goal,
                              image if models.config["roles"]["choose"].get("vision") else None)
    for ob in observers:
        ob.thinking(step, obs.mode, context, [o.label for o in options], models.model_for("choose")[1])
    for attempt in (1, 2):
        reply, usage = models.call("choose", messages, max_tokens=20)
        log.count("model_calls")
        log.count("model_tokens", (usage.prompt_tokens or 0) + (usage.completion_tokens or 0))
        log.event("model_call", reply=reply[:300], **usage.__dict__)
        option, why = resolve(reply, options, obs, grid_marks(state, obs.nav.map_id, obs.screen_map))
        for ob in observers:
            ob.chose(step, reply, option.label if option is not None else None, usage)
        if option is not None:
            return option, reply
        log.count("invalid_replies")
        log.event("invalid_reply", attempt=attempt, why=why, detail=reply[:200])
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": f"{why} End your reply with ANSWER: and a number from 1 to "
                      f"{len(options)} (or ANSWER: GO x y with a cell visible on the grid)."}]
    return None, reply


def make_plan(models: Models, log: RunLog, obs: Observation, state: AgentState, n: int, reason: str,
              observers=(), image=None, rom_path=None) -> None:
    """Ask the `plan` role for SITUATION / PLAN / NEXT; keep the previous plan if it fails.
    With the ROM's path, the planner also gets the Town Map places near the current one (A12)."""
    text = planner.user_message(describe(obs, state), state, reason, planner.nearby_places(rom_path, obs.place))
    content = ([{"type": "text", "text": text}, image_part(image)]
               if image is not None and models.config["roles"]["plan"].get("vision") else text)
    messages = [{"role": "system", "content": planner.system_prompt(state.goal)}, {"role": "user", "content": content}]
    try:
        reply, usage = models.call("plan", messages)
    except ModelError as e:
        log.count("plan_errors")
        log.event("plan_error", detail=str(e)[:300])
        return
    log.count("model_calls")
    log.count("plan_calls")
    log.count("model_tokens", (usage.prompt_tokens or 0) + (usage.completion_tokens or 0))
    log.event("model_call", reply=reply[:800], **usage.__dict__)
    if reply.strip():
        state.plan, state.plan_at = planner.clean(reply), n
        state.map_notes |= planner.map_notes(reply)
        state.events.append(f"#{n} new plan ({reason})")
        for ob in observers:
            ob.planned(n, reason, state.plan)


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
    events: list[str] = field(default_factory=list)  # journal written by code: map changes, texts, plans, claims
    plan: str = ""  # latest planner output
    plan_at: int = 0  # decision it was made at
    notes: list[str] = field(default_factory=list)  # the picker's recent one-sentence observations
    arrived: list | None = None  # [map, from_map, decision, x, y] of the last map change
    no_progress: int = 0  # decisions in a row without a step or map change
    map_notes: dict = field(default_factory=dict)  # map id -> planner's description (inferred, not a fact)
    talk: list[str] = field(default_factory=list)  # pages of the conversation in progress
    talk_from: int = 0  # decision its first page was read at
    heard: dict = field(default_factory=dict)  # conversation text -> times heard
    last_talk: dict | None = None  # {"from": n, "to": n, "map": id, "text": all pages} of the last finished one
    heard_on: dict = field(default_factory=dict)  # map id -> first words of distinct conversations there
    places: dict = field(default_factory=dict)  # map id -> Town Map location text (A12)

    def to_dict(self) -> dict:
        return {"goal": self.goal, "memory": self.memory.to_dict(), "history": list(self.history),
                "picks": [[list(k), n] for k, n in self.picks.items()], "start_map": self.start_map,
                "decisions": self.decisions, "milestones": copy.deepcopy(self.milestones),
                "party_verified": self.party_verified, "events": list(self.events), "plan": self.plan,
                "plan_at": self.plan_at, "notes": list(self.notes), "arrived": self.arrived,
                "no_progress": self.no_progress, "map_notes": {str(k): v for k, v in self.map_notes.items()},
                "talk": list(self.talk), "talk_from": self.talk_from, "last_talk": copy.deepcopy(self.last_talk),
                "heard": dict(self.heard), "heard_on": {str(k): list(v) for k, v in self.heard_on.items()},
                "places": {str(k): v for k, v in self.places.items()}}

    @classmethod
    def from_dict(cls, d: dict) -> AgentState:
        return cls(goal=d["goal"], memory=SpatialMemory.from_dict(d["memory"]), history=list(d["history"]),
                   picks=Counter({_tuples(k): n for k, n in d["picks"]}), start_map=d["start_map"],
                   decisions=d["decisions"], milestones=d.get("milestones", []),
                   party_verified=d.get("party_verified"), events=d.get("events", []), plan=d.get("plan", ""),
                   plan_at=d.get("plan_at", 0), notes=d.get("notes", []), arrived=d.get("arrived"),
                   no_progress=d.get("no_progress", 0),
                   map_notes={int(k): v for k, v in d.get("map_notes", {}).items()}, talk=d.get("talk", []),
                   talk_from=d.get("talk_from", 0), heard=d.get("heard", {}), last_talk=d.get("last_talk"),
                   heard_on={int(k): v for k, v in d.get("heard_on", {}).items()},
                   places={int(k): v for k, v in d.get("places", {}).items()})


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
    state.events.append(f"#{n} claimed milestone \"{text}\": {status}")
    log.count("milestones_confirmed" if status == "confirmed" else "milestones_pending")
    if on_checkpoint is not None:
        try:
            rec = rec | {"checkpoint": str(on_checkpoint(f"m{len(state.milestones):02d}"))}
        except OSError as e:  # never claim a checkpoint that was not written
            rec = rec | {"checkpoint": None, "checkpoint_error": str(e)}
    log.milestone(rec)
    return rec


def end_talk(state: AgentState, n: int, map_id) -> bool:
    """Close the conversation in progress (the dialogue box is gone). True if there was one."""
    if not state.talk:
        return False
    text = " / ".join(state.talk)
    start = state.talk_from
    times = state.heard[text] = state.heard.get(text, 0) + 1
    said = state.heard_on.setdefault(map_id, []) if map_id is not None else []
    if times == 1 and len(said) < HEARD_PER_MAP:
        said.append(text[:HEARD_CHARS])
    state.last_talk = {"from": start, "to": n, "map": map_id, "text": text[:MAX_TALK_CHARS], "times": times}
    again = f", heard {times} times now: nothing new" if times > 1 else ""
    state.events.append(f"#{start}-{n} conversation ({len(state.talk)} pages{again}): \"{text[:90]}...\"")
    state.talk = []
    return True


def journal(state: AgentState, obs: Observation, after, n: int, res: Outcome) -> bool:
    """Code-written memory after an action: map changes, text read, progress. True if the map changed."""
    changed = after.status == "current" and obs.nav.status == "current" and after.map_id != obs.nav.map_id
    if changed:
        state.arrived = [after.map_id, obs.nav.map_id, n, after.x, after.y]
        visits = state.memory.map(after.map_id).arrivals
        state.events.append(f"#{n} map {obs.nav.map_id} -> map {after.map_id} at x {after.x}, y {after.y} "
                            f"({'first visit' if visits <= 1 else f'entered {visits} times'})")
    if res.pages:
        if not state.talk:
            state.talk_from = n
        state.talk += list(res.pages)
    state.no_progress = 0 if res.steps or res.map_changes or obs.mode != "overworld" else state.no_progress + 1
    return changed


GO_MAX_DISTANCE = 20  # GO may name a cell off screen (e.g. a door remembered by the planner); go_to walks toward it
LATE_VERIFY_WINDOW = 10  # decisions after a pending claim in which an observed party increase confirms it


def verify_pending(runner: Runner, log: RunLog, state: AgentState, n: int, on_checkpoint=None) -> dict | None:
    """The party just grew: confirm the most recent pending claim if it is recent (the agent often
    claims at the YES prompt, a few decisions before the game adds the Pokémon). Called at a boundary."""
    party = read_party_count(runner)
    pending = [m for m in state.milestones if m["status"] == "pending_review" and n - m["decision"] <= LATE_VERIFY_WINDOW]
    if not pending or party is None or state.party_verified is None or party <= state.party_verified:
        return None
    claim = pending[-1]
    rec = {"decision": n, "text": claim["text"], "norm": claim["norm"], "status": "confirmed",
           "verified_by": f"party count {state.party_verified} -> {party}, {n - claim['decision']} decisions after the claim",
           "claimed_at": claim["decision"], "evidence": claim["evidence"]}
    state.party_verified = party
    state.milestones.append(rec)
    state.events.append(f"#{n} milestone \"{claim['text']}\" confirmed (party grew)")
    log.count("milestones_confirmed")
    if on_checkpoint is not None:
        try:
            rec = rec | {"checkpoint": str(on_checkpoint(f"m{len(state.milestones):02d}"))}
        except OSError as e:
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
    verify_pending(runner, log, state, state.decisions + 1, on_checkpoint)  # e.g. resumed right after a claim
    model_errors = 0
    map_changed = talked = False
    first = state.decisions + 1
    for n in range(first, state.decisions + max_actions + 1):
        obs = observe(runner)
        for mid in memory.maps:  # every map walked on, including those from a resumed checkpoint (A12)
            if mid not in state.places and (text := place_text(location(runner.rom_path, mid), mid)):
                state.places[mid] = text
        party = read_party_count(runner)
        if party != party_seen:  # for evaluation (did the agent notice?); not shown to the model
            log.event("party_count_changed", before=party_seen, after=party, decision=n)
            party_seen = party
            verify_pending(runner, log, state, n, on_checkpoint)  # between actions: a safe boundary
        if obs.mode not in ("dialogue", "choice", "transition") and end_talk(state, n - 1, obs.nav.map_id):
            talked = True
        spot = (obs.mode, obs.nav.map_id, obs.nav.x, obs.nav.y)
        all_options = legal_options(obs, memory, state.start_map)
        options = all_options
        if obs.mode == "overworld":  # dialogue/menus legitimately repeat the same option in place
            options = [o for o in all_options if picks[_pick_key(spot, o)] < REPEAT_LIMIT] or all_options
        withheld = [o.label for o in all_options if o not in options]
        if withheld:
            log.count("options_withheld", len(withheld))
        try:
            image = grid_image(runner, obs, state)
            why = (planner.reason_to_plan(state, n, map_changed, talked, resumed=n == first and state.plan != "")
                   if obs.mode == "overworld" and "plan" in models.config["roles"] else None)  # no role: no planner
            if why:
                make_plan(models, log, obs, state, n, why, observers, image, runner.rom_path)
                map_changed = talked = False
            option, reply = (choose(models, log, obs, options, state, n, observers, withheld, image)
                             if len(options) > 1 else (options[0], ""))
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
        if option is None:
            log.count("recoveries")
            option = Option("wait")
        reason_text = " ".join(ln.strip() for ln in reply.splitlines()
                               if ln.strip() and not re.match(r"(ANSWER|MILESTONE):", ln.strip(), re.I))
        if reason_text:
            state.notes = (state.notes + [f"#{n} at map {obs.nav.map_id} ({obs.nav.x},{obs.nav.y}): {reason_text[:200]}"])[-NOTES_KEPT:]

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
        history.append(f"#{n} {option.label} -> {res.reason}" + (f" ({res.steps} steps)" if res.steps else "")
                       + (f" [{res.pages[0]}]" if res.pages else ""))
        map_changed = journal(state, obs, observe(runner).nav, n, res) or map_changed
        for ob in observers:
            ob.outcome(n, option.label, history[-1].split(" -> ", 1)[1], dict(log.counters))
        del state.events[:-50]  # the journal keeps the last 50 entries
        if res.termination == "emulator_stopped":
            return log.close("stopped", "emulator_stopped")
    return log.close("budget_exhausted", "max_actions")
