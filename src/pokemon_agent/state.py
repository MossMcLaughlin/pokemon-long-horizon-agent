"""What the agent remembers between decisions (saved in checkpoints as agent.json), and the code-written journal."""

from __future__ import annotations

import copy
import re
from collections import Counter
from dataclasses import dataclass, field

from pokemon_agent import battles, goals, journey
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
    events: list[str] = field(default_factory=list)  # journal written by code: map changes, texts, plans, milestones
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
    last_seen: dict = field(default_factory=dict)  # map id -> {appearance: [x, y, decision]} when last on screen
    sign_texts: dict = field(default_factory=dict)  # map id -> {"x,y": first words the sign showed}
    reading: list | None = None  # [map id, x, y] of the sign whose text is being read now
    plan_failed_at: int = 0  # decision of the last failed planner call (planner.RETRY_AFTER)
    entered_at: dict = field(default_factory=dict)  # map id -> decision it was last entered (planner view order)
    plan_parts: dict = field(default_factory=dict)  # planner.parse of the current plan, + "moves" and "now"
    move_at: int = 0  # index of the plan's current move in plan_parts["moves"] (planner.moves); done when past the end
    knowledge: list = field(default_factory=list)  # the agent's own game notes: {"text", "at", "map"} (LEARNED)
    ruled_out: list = field(default_factory=list)  # {"text", "at"}: guesses the planner found wrong (RULED OUT)
    story: list = field(default_factory=list)  # code-written: milestones, first arrivals, battles, party changes
    talked: dict = field(default_factory=dict)  # map id -> appearances the talk skill opened text with
    stall_mark: list = field(default_factory=list)  # [cells walked, maps known, conversations] at stall_since
    stall_since: int = 0  # decision since which nothing new was reached
    battle_seen: str = "none"  # in_battle at the last decision (to notice a battle ending)
    battle: dict | None = None  # the battle in progress (battles.start / note)
    battles: list = field(default_factory=list)  # code-written one-line summaries of finished battles (battles.summary)
    bag_seen: list | None = None  # [[item, qty], ...] at the last decision (to notice items gained or lost)
    evidence: list = field(default_factory=list)  # code-written facts (battle won, bag change, "received"): {"at", "text"}
    goals: list = field(default_factory=list)  # the to-do list (goals.py): {"id", "text", "status", "since", ...}
    progress: int = 0  # code-counted progress: story lines and evidence added so far (goals: worth retrying?)
    visits: list = field(default_factory=list)  # [map id, decision] of every map entered, in order (journey.py)
    benchmark: dict = field(default_factory=dict)  # milestone id -> record with stats (benchmark.py, code-checked)
    battle_counts: dict = field(default_factory=dict)  # battle outcome -> how many (won, ran away, caught it, lost)
    run_name: str = ""  # the official run this state belongs to (e.g. RUN001), kept across resumes
    resume: list | None = None  # [map, kind, arg, x, y, decision, times]: a walk a wild battle cut short (D-109)
    last_center: int | None = None  # map of the last Pokémon Center whose nurse healed the party: where a blackout
    # returns you (the game sets it when the nurse heals; D-111)

    def to_dict(self) -> dict:
        return {"goal": self.goal, "memory": self.memory.to_dict(), "history": list(self.history),
                "picks": [[list(k), n] for k, n in self.picks.items()], "start_map": self.start_map,
                "decisions": self.decisions, "events": list(self.events), "plan": self.plan,
                "plan_at": self.plan_at, "arrived": self.arrived,
                "no_progress": self.no_progress,
                "talk": list(self.talk), "talk_from": self.talk_from, "last_talk": copy.deepcopy(self.last_talk),
                "heard": dict(self.heard), "heard_on": {str(k): list(v) for k, v in self.heard_on.items()},
                "places": {str(k): v for k, v in self.places.items()}, "plan_mark": copy.deepcopy(self.plan_mark),
                "people_seen": {str(k): list(v) for k, v in self.people_seen.items()},
                "last_seen": {str(k): copy.deepcopy(v) for k, v in self.last_seen.items()},
                "sign_texts": {str(k): dict(v) for k, v in self.sign_texts.items()}, "reading": self.reading,
                "plan_failed_at": self.plan_failed_at, "entered_at": {str(k): v for k, v in self.entered_at.items()},
                "plan_parts": copy.deepcopy(self.plan_parts), "move_at": self.move_at,
                "knowledge": copy.deepcopy(self.knowledge), "ruled_out": copy.deepcopy(self.ruled_out),
                "story": list(self.story), "talked": {str(k): list(v) for k, v in self.talked.items()},
                "stall_mark": list(self.stall_mark), "stall_since": self.stall_since, "battle_seen": self.battle_seen,
                "battle": copy.deepcopy(self.battle), "battles": list(self.battles), "bag_seen": self.bag_seen,
                "evidence": copy.deepcopy(self.evidence),
                "goals": copy.deepcopy(self.goals), "progress": self.progress,
                "visits": copy.deepcopy(self.visits), "benchmark": copy.deepcopy(self.benchmark),
                "battle_counts": dict(self.battle_counts), "run_name": self.run_name, "resume": self.resume,
                "last_center": self.last_center}

    @classmethod
    def from_dict(cls, d: dict) -> AgentState:
        st = cls(goal=d["goal"], memory=SpatialMemory.from_dict(d["memory"]), history=list(d["history"]),
                 picks=Counter({_tuples(k): n for k, n in d["picks"]}), start_map=d["start_map"],
                 decisions=d["decisions"], events=d.get("events", []), plan=d.get("plan", ""),
                 plan_at=d.get("plan_at", 0), arrived=d.get("arrived"),
                 no_progress=d.get("no_progress", 0),
                 talk=d.get("talk", []),
                 talk_from=d.get("talk_from", 0), heard=d.get("heard", {}), last_talk=d.get("last_talk"),
                 heard_on={int(k): v for k, v in d.get("heard_on", {}).items()},
                 places={int(k): v for k, v in d.get("places", {}).items()}, plan_mark=d.get("plan_mark", {}),
                 people_seen={int(k): v for k, v in d.get("people_seen", {}).items()},
                 last_seen={int(k): v for k, v in d.get("last_seen", {}).items()},
                 sign_texts={int(k): v for k, v in d.get("sign_texts", {}).items()}, reading=d.get("reading"),
                 plan_failed_at=d.get("plan_failed_at", 0),
                 entered_at={int(k): v for k, v in d.get("entered_at", {}).items()},
                 plan_parts=d.get("plan_parts", {}), move_at=d.get("move_at", 0),
                 knowledge=d.get("knowledge", []), ruled_out=d.get("ruled_out", []), story=d.get("story", []),
                 talked={int(k): v for k, v in d.get("talked", {}).items()}, stall_mark=d.get("stall_mark", []),
                 stall_since=d.get("stall_since", 0), battle_seen=d.get("battle_seen", "none"),
                 battle=d.get("battle"), battles=d.get("battles", []), bag_seen=d.get("bag_seen"),
                 evidence=d.get("evidence", []),
                 goals=d.get("goals", []), progress=d.get("progress", 0),
                 visits=d.get("visits", []), benchmark=d.get("benchmark", {}),
                 battle_counts=d.get("battle_counts", {}), run_name=d.get("run_name", ""),
                 resume=d.get("resume"), last_center=d.get("last_center"))
        if st.last_center is None:  # checkpoints from before D-111: the latest-entered map where a nurse said so
            healed = [int(m) for m, texts in st.heard_on.items() if any(HEALED in t for t in texts)]
            st.last_center = max(healed, key=lambda m: st.entered_at.get(m, 0), default=None)
        jumps = journey.blackout_jumps(st)  # D-113: before it, a blackout on foot was saved as an exit
        for (a, _), (b, at) in zip(st.visits, st.visits[1:]):
            if at in jumps and not any((a, b) == (c, e) for (c, _), (e, t) in zip(st.visits, st.visits[1:])
                                       if t not in jumps):
                m = st.memory.map(a)
                m.warps = {k: v for k, v in m.warps.items() if v[0] != b}
        goals.tidy(st)  # goals saved before code cleaned what the planner copied back
        return st


def _tuples(v):
    return tuple(_tuples(x) for x in v) if isinstance(v, list) else v


PEOPLE_PER_MAP = 6
SIGN_CHARS = 60


def note_screen(state: AgentState, obs: Observation, n: int = 0) -> None:
    """Remember who and what was seen on this map, and where and when each was last on screen (people move, so a
    position is only where it was then: a player remembers where Oak stood the last time)."""
    if obs.screen_map is None or obs.nav.status != "current":
        return
    seen = state.people_seen.setdefault(obs.nav.map_id, [])
    where = state.last_seen.setdefault(obs.nav.map_id, {})
    for (x, y), look in obs.screen_map.looks.items():
        what = look.split(",")[0]
        if what not in seen and len(seen) < PEOPLE_PER_MAP:
            seen.append(what)
        if what in seen:
            where[what] = [x, y, n]


def end_talk(state: AgentState, n: int, map_id) -> bool:
    """Close the conversation in progress (the dialogue box is gone). True if there was one."""
    if not state.talk:
        return False
    text = " / ".join(state.talk)
    start = state.talk_from
    times = state.heard[text] = state.heard.get(text, 0) + 1
    said = state.heard_on.setdefault(map_id, []) if map_id is not None else []
    flat = text.replace(" / ", " ")
    fight = (state.battle is not None or battles.ENEMY.search(flat) or " used " in flat
             or "Got away safely" in flat)  # kept in battle records (the flee page closes after the battle ends)
    if times == 1 and len(said) < HEARD_PER_MAP and not fight:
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


def sign_reads(state: AgentState, map_id: int, cell: tuple) -> int:
    """Times the sign at `cell` on `map_id` has been read (0: never)."""
    text = state.sign_texts.get(map_id, {}).get(f"{cell[0]},{cell[1]}")
    return max((k for t, k in state.heard.items() if t[:SIGN_CHARS] == text), default=0) if text else 0


def conversations(state: AgentState) -> int:
    """Distinct conversations and signs heard, battle pages left out (each battle's pages are new text: counting them
    made every wild battle look like progress, RUN008)."""
    return sum(len(v) for v in state.heard_on.values())


def add_story(state: AgentState, text: str) -> None:
    """A code-written story line (each one counts as progress)."""
    if text not in state.story:
        state.story.append(text)
        del state.story[:-STORY_MAX]
        state.progress += 1


def note_changes(state: AgentState, obs: Observation, n: int, party: int | None, party_before: int | None,
                 pending: dict) -> None:
    """Before decision `n`: notice what changed since the last one, add story lines (code-written, so they cannot
    be invented) and planner triggers to `pending`."""
    if obs.nav.status == "current":
        if obs.nav.in_battle in ("wild", "trainer") and state.battle is None:
            state.battle = battles.start(obs.nav.in_battle, n)
        if state.battle_seen in ("wild", "trainer") and obs.nav.in_battle == "none":
            record = state.battle or battles.start(state.battle_seen, n)
            line = battles.summary(record, n - 1, obs.party)
            state.battles = (state.battles + [line])[-battles.BATTLES_KEPT:]
            result = battles.outcome(record, obs.party)
            key = result.split(" (")[0]
            state.battle_counts[key] = state.battle_counts.get(key, 0) + 1
            if record["kind"] == "trainer" or not result.startswith(("won", "ran")):
                add_story(state, line)
            routine = record["kind"] == "wild" and result == "won" and any(
                "wild battle" in b and ": won;" in b for b in state.battles[:-1])  # only the first wild win counts
            if result.startswith(("won", "caught")) and not routine:
                add_evidence(state, n, f"{record['kind']} battle {result}")
            state.battle = None
            low = any(m.max_hp and m.hp / m.max_hp < LOW_HP for m in obs.party if m.level > 0)
            if record["kind"] == "trainer" or not result.startswith(("won", "ran")) or low:
                pending["battle"] = f"a battle just ended: {line}"
            # a routine wild battle (won or ran, HP fine) leaves the plan as it was: the move it interrupted comes
            # up again (RUN009: a replan after each wild battle dropped "go to x 1, y 14", the way to the forest exit)
        state.battle_seen = obs.nav.in_battle
        text = state.places.get(obs.nav.map_id, "")
        if text.endswith("(outdoors)") and not any(s.endswith(f"reached {text.split(' (')[0]}") for s in state.story):
            add_story(state, f"#{n} reached {text.split(' (')[0]}")
    if party is not None and party_before is not None and party != party_before:
        names = ", ".join(m.name for m in obs.party if m.level > 0)  # not "???????????" before the data is written
        add_story(state, f"#{n} party size {party_before} -> {party}" + (f" ({names})" if names else ""))
        pending["party"] = f"your party changed: {party_before} -> {party} Pokémon"
    bag = [list(item) for item in obs.bag]
    if state.bag_seen is not None and obs.mode != "unknown":
        names = lambda b: {name for name, _ in b}
        for name in sorted(names(bag) - names(state.bag_seen)):
            add_evidence(state, n, f"bag gained {name}")
            said = " / ".join(state.talk)[-240:]  # the conversation it came with, if any (it is still open)
            # RUN009: with OAK's PARCEL in the bag and the clerk's "Will you take it to him?" heard, the plan went
            # on looking for Viridian's gym for ~50 decisions: getting an item never triggered a plan
            pending["item"] = (f"you just got {name}" + (f' (the game said: "{said}")' if said else "")
                               + ": read it, it may change the plan")
        for name in sorted(names(state.bag_seen) - names(bag)):
            add_evidence(state, n, f"bag no longer has {name}")
    state.bag_seen = bag
    alive = [m for m in obs.party if m.level > 0]  # a new Pokémon's data is written a moment after the count
    if alive and all(m.hp == 0 for m in alive) and not any("party fainted" in s for s in state.story[-3:]):
        add_story(state, f"#{n} the whole party fainted")  # once: it stays true for several decisions (RUN008)
    mark = [sum(len(m.visited) for m in state.memory.maps.values()), len(state.memory.maps), conversations(state)]
    if mark != state.stall_mark:
        state.stall_mark, state.stall_since = mark, n


HEALED = "fighting fit"  # the nurse: "Thank you! / Your POKéMON are / fighting fit!"
LOW_HP = 0.35  # after a wild battle, a Pokémon below this share of its HP makes the planner look again
EVIDENCE_KEPT = 30
EVIDENCE_REPEAT = 10  # decisions within which the same evidence text is not added again
RECEIVED = re.compile(r"\b(received|obtained|got)\b(?!\s+away).+!|\bBADGE\b", re.IGNORECASE)


def add_evidence(state: AgentState, n: int, text: str) -> None:
    if any(e["text"] == text and n - e["at"] <= EVIDENCE_REPEAT for e in state.evidence):
        return  # the same page read again over a few actions is one piece of evidence
    state.evidence.append({"at": n, "text": text})
    state.progress += 1
    del state.evidence[:-EVIDENCE_KEPT]


def note_result(state: AgentState, option, res, obs: Observation, n: int) -> None:
    """After decision `n`'s action: who was talked to, a sign being read, whether the plan's NEXT was done."""
    if state.battle is None and obs.nav.in_battle in ("wild", "trainer"):
        state.battle = battles.start(obs.nav.in_battle, n)
    if state.battle is not None or any(battles.ENEMY.search(p) for p in res.pages):
        if state.battle is None:  # the action that ran into the battle already showed its first page
            state.battle = battles.start("trainer" if any("wants to fight" in p for p in res.pages) else "wild", n)
        battles.note(state.battle, option, res.pages, {m for mon in obs.party for m, _ in mon.moves})
    if option.kind == "select" and state.talk and res.termination == "completed":
        state.talk.append(f"(you chose {option.arg})")  # D-114: the answers are part of what a loop repeats
    for page in res.pages:
        if HEALED in page.replace(" / ", " "):
            state.last_center = obs.nav.map_id
        if RECEIVED.search(page.replace(" / ", " ")):
            add_evidence(state, n, f'read "{page}"')
    if option.kind == "talk" and res.reason == "dialogue_appeared":
        if option.arg == "sign":
            state.reading = [obs.nav.map_id, *option.target]
        else:
            done = state.talked.setdefault(obs.nav.map_id, [])
            if option.arg not in done:
                done.append(option.arg)
    key = (state.plan_parts.get("now") or {}).get("key")  # the plan's current move, resolved this decision
    if key and [option.kind, option.arg, list(option.target)] == key:
        if res.reason in ("arrived", "dialogue_appeared") or res.map_changes or (option.kind == "explore" and res.steps):
            state.move_at += 1  # the next move of the plan comes up
