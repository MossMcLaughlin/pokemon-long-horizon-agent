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
HEARD_PER_MAP = 3
HEARD_CHARS = 70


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
                "plan_failed_at": self.plan_failed_at, "entered_at": {str(k): v for k, v in self.entered_at.items()}}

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
                   entered_at={int(k): v for k, v in d.get("entered_at", {}).items()})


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
