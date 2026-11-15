"""What the agent remembers between decisions (saved in checkpoints as agent.json), and the code-written journal."""

from __future__ import annotations

import copy
from collections import Counter
from dataclasses import dataclass, field

from pokemon_agent.environment import Observation
from pokemon_agent.memory import SpatialMemory
from pokemon_agent.options import Outcome

GOAL = "Play and beat Pokémon Blue"
MAX_TALK_CHARS = 900
HEARD_PER_MAP = 6
HEARD_CHARS = 300  # instructions often come at the end of a conversation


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
    arrived: list | None = None  # [map, from_map, decision, x, y] of the last map change
    no_progress: int = 0  # decisions in a row without a step or map change
    talk: list[str] = field(default_factory=list)  # pages of the conversation in progress
    talk_from: int = 0  # decision its first page was read at
    heard: dict = field(default_factory=dict)  # conversation text -> times heard
    last_talk: dict | None = None  # {"from": n, "to": n, "map": id, "text": all pages} of the last finished one
    heard_on: dict = field(default_factory=dict)  # map id -> first words of distinct conversations there
    places: dict = field(default_factory=dict)  # map id -> Town Map location text (A13)
    plan_mark: dict = field(default_factory=dict)  # planner.progress_mark when the current plan was made
    people_seen: dict = field(default_factory=dict)  # map id -> appearances of people/objects ever seen there
    sign_texts: dict = field(default_factory=dict)  # map id -> {"x,y": first words the sign showed}
    reading: list | None = None  # [map id, x, y] of the sign whose text is being read now
    plan_failed_at: int = 0  # decision of the last failed planner call (planner.RETRY_AFTER)
    entered_at: dict = field(default_factory=dict)  # map id -> decision it was last entered (planner view order)
    plan_parts: dict = field(default_factory=dict)  # planner.parse of the current plan, + next_key / next_refused
    next_reached: int = 0  # decision the current plan's NEXT was carried out (0 = not yet)
    knowledge: list = field(default_factory=list)  # the agent's own game notes: {"text", "at", "map"} (LEARNED)
    ruled_out: list = field(default_factory=list)  # {"text", "at"}: guesses the planner found wrong (RULED OUT)
    story: list = field(default_factory=list)  # code-written: milestones, first arrivals, battles, party changes
    talked: dict = field(default_factory=dict)  # map id -> appearances the talk skill opened text with
    stall_mark: list = field(default_factory=list)  # [cells walked, maps known, conversations] at stall_since
    stall_since: int = 0  # decision since which nothing new was reached
    battle_seen: str = "none"  # in_battle at the last decision (to notice a battle ending)

    def to_dict(self) -> dict:
        return {"goal": self.goal, "memory": self.memory.to_dict(), "history": list(self.history),
                "picks": [[list(k), n] for k, n in self.picks.items()], "start_map": self.start_map,
                "decisions": self.decisions, "milestones": copy.deepcopy(self.milestones),
                "party_verified": self.party_verified, "events": list(self.events), "plan": self.plan,
                "plan_at": self.plan_at, "arrived": self.arrived,
                "no_progress": self.no_progress,
                "talk": list(self.talk), "talk_from": self.talk_from, "last_talk": copy.deepcopy(self.last_talk),
                "heard": dict(self.heard), "heard_on": {str(k): list(v) for k, v in self.heard_on.items()},
                "places": {str(k): v for k, v in self.places.items()}, "plan_mark": copy.deepcopy(self.plan_mark),
                "people_seen": {str(k): list(v) for k, v in self.people_seen.items()},
                "sign_texts": {str(k): dict(v) for k, v in self.sign_texts.items()}, "reading": self.reading,
                "plan_failed_at": self.plan_failed_at, "entered_at": {str(k): v for k, v in self.entered_at.items()},
                "plan_parts": copy.deepcopy(self.plan_parts), "next_reached": self.next_reached,
                "knowledge": copy.deepcopy(self.knowledge), "ruled_out": copy.deepcopy(self.ruled_out),
                "story": list(self.story), "talked": {str(k): list(v) for k, v in self.talked.items()},
                "stall_mark": list(self.stall_mark), "stall_since": self.stall_since, "battle_seen": self.battle_seen}

    @classmethod
    def from_dict(cls, d: dict) -> AgentState:
        return cls(goal=d["goal"], memory=SpatialMemory.from_dict(d["memory"]), history=list(d["history"]),
                   picks=Counter({_tuples(k): n for k, n in d["picks"]}), start_map=d["start_map"],
                   decisions=d["decisions"], milestones=d.get("milestones", []),
                   party_verified=d.get("party_verified"), events=d.get("events", []), plan=d.get("plan", ""),
                   plan_at=d.get("plan_at", 0), arrived=d.get("arrived"),
                   no_progress=d.get("no_progress", 0),
                   talk=d.get("talk", []),
                   talk_from=d.get("talk_from", 0), heard=d.get("heard", {}), last_talk=d.get("last_talk"),
                   heard_on={int(k): v for k, v in d.get("heard_on", {}).items()},
                   places={int(k): v for k, v in d.get("places", {}).items()}, plan_mark=d.get("plan_mark", {}),
                   people_seen={int(k): v for k, v in d.get("people_seen", {}).items()},
                   sign_texts={int(k): v for k, v in d.get("sign_texts", {}).items()}, reading=d.get("reading"),
                   plan_failed_at=d.get("plan_failed_at", 0),
                   entered_at={int(k): v for k, v in d.get("entered_at", {}).items()},
                   plan_parts=d.get("plan_parts", {}), next_reached=d.get("next_reached", 0),
                   knowledge=d.get("knowledge", []), ruled_out=d.get("ruled_out", []), story=d.get("story", []),
                   talked={int(k): v for k, v in d.get("talked", {}).items()}, stall_mark=d.get("stall_mark", []),
                   stall_since=d.get("stall_since", 0), battle_seen=d.get("battle_seen", "none"))


def _tuples(v):
    return tuple(_tuples(x) for x in v) if isinstance(v, list) else v


PEOPLE_PER_MAP = 6
SIGN_CHARS = 60


def note_screen(state: AgentState, obs: Observation) -> None:
    """Remember who and what was seen on this map (appearance only; people move, so no positions)."""
    if obs.screen_map is None or obs.nav.status != "current":
        return
    seen = state.people_seen.setdefault(obs.nav.map_id, [])
    for look in obs.screen_map.looks.values():
        what = look.split(",")[0]
        if what not in seen and len(seen) < PEOPLE_PER_MAP:
            seen.append(what)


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
    if state.reading and state.reading[0] == map_id:  # the conversation was a sign: remember what it says there
        state.sign_texts.setdefault(map_id, {})[f"{state.reading[1]},{state.reading[2]}"] = text[:SIGN_CHARS]
    state.reading = None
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
        state.entered_at[after.map_id] = n
        visits = state.memory.map(after.map_id).arrivals
        state.events.append(f"#{n} map {obs.nav.map_id} -> map {after.map_id} at x {after.x}, y {after.y} "
                            f"({'first visit' if visits <= 1 else f'entered {visits} times'})")
    if res.pages:
        if not state.talk:
            state.talk_from = n
        for page in res.pages:  # a new page scrolls up the previous page's last line: keep it once
            lines = page.split(" / ")
            if state.talk and lines and state.talk[-1].split(" / ")[-1] == lines[0]:
                lines = lines[1:]
            if lines:
                state.talk.append(" / ".join(lines))
    state.no_progress = 0 if res.steps or res.map_changes or obs.mode != "overworld" else state.no_progress + 1
    return changed


STORY_MAX = 30  # code-written story lines kept (the planner sees the last prompt.STORY_SHOWN)


def _story(state: AgentState, text: str) -> None:
    if text not in state.story:
        state.story.append(text)
        del state.story[:-STORY_MAX]


def note_changes(state: AgentState, obs: Observation, n: int, party: int | None, party_before: int | None,
                 pending: dict) -> None:
    """Before decision `n`: notice what changed since the last one, add story lines (code-written, so they cannot
    be invented) and planner triggers to `pending`."""
    if obs.nav.status == "current":
        if state.battle_seen in ("wild", "trainer") and obs.nav.in_battle == "none":
            hp = ", ".join(f"{m.name} {m.hp}/{m.max_hp}" for m in obs.party)
            if state.battle_seen == "trainer":
                _story(state, f"#{n} a trainer battle ended (party HP: {hp})")
            pending["battle"] = f"a {state.battle_seen} battle just ended (party HP: {hp})"
        state.battle_seen = obs.nav.in_battle
        text = state.places.get(obs.nav.map_id, "")
        if text.endswith("(outdoors)") and not any(s.endswith(f"reached {text.split(' (')[0]}") for s in state.story):
            _story(state, f"#{n} reached {text.split(' (')[0]}")
    if party is not None and party_before is not None and party != party_before:
        names = ", ".join(m.name for m in obs.party)
        _story(state, f"#{n} party size {party_before} -> {party}" + (f" ({names})" if names else ""))
        pending["party"] = f"your party changed: {party_before} -> {party} Pokémon"
    if obs.party and all(m.hp == 0 for m in obs.party):
        _story(state, f"#{n} the whole party fainted")
    mark = [sum(len(m.visited) for m in state.memory.maps.values()), len(state.memory.maps), len(state.heard)]
    if mark != state.stall_mark:
        state.stall_mark, state.stall_since = mark, n


def note_result(state: AgentState, option, res, obs: Observation, n: int) -> None:
    """After decision `n`'s action: who was talked to, a sign being read, whether the plan's NEXT was done."""
    if option.kind == "talk" and res.reason == "dialogue_appeared":
        if option.arg == "sign":
            state.reading = [obs.nav.map_id, *option.target]
        else:
            done = state.talked.setdefault(obs.nav.map_id, [])
            if option.arg not in done:
                done.append(option.arg)
    key = state.plan_parts.get("next_key")
    if key and not state.next_reached and [option.kind, option.arg, list(option.target)] == key:
        if res.reason in ("arrived", "dialogue_appeared") or res.map_changes or (option.kind == "explore" and res.steps):
            state.next_reached = n
