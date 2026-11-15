"""What the models read: the system prompt, the situation text (`describe`), the grid screenshot, the request.

Everything here is written by code from allowed reads and memory; nothing here decides or presses anything.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pokemon_agent.environment import Observation
from pokemon_agent.memory import DELTAS
from pokemon_agent.models import image_part
from pokemon_agent.options import REPEAT_LIMIT, Option
from pokemon_agent.runner import Runner
from pokemon_agent.screenshot import with_grid

if TYPE_CHECKING:
    from pokemon_agent.state import AgentState

HISTORY = 6
EVENTS_SHOWN = 20  # planner view
TALK_SHOWN_FOR = 12  # decisions the last conversation stays in the prompt
MAPS_FULL = 8  # planner view: maps shown in full besides the current one (most recently entered); the rest by name
SHORT_TEXT = 70  # characters of each remembered conversation shown in map lines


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


def _edges(smap) -> str:
    """Cells numbered below 0 lie past this map's top/left edge: reachable open ones are a way to the next area."""
    ways = []
    for direction, side in (("up", "north (y below 0)"), ("left", "west (x below 0)")):
        if cells := smap.off_map(direction):
            ways.append(f"{side} at " + ", ".join(f"({x},{y})" for x, y in cells))
    return ("Past this map's edge, the next area is open to the " + "; ".join(ways)
            + ". Walking onto those cells leaves this map.") if ways else ""


def _about(state: AgentState, map_id: int) -> str:
    """What code knows about a map a door leads to: its Town Map name, who was seen and what was heard there."""
    facts = [state.places[map_id]] if map_id in state.places else []
    if state.people_seen.get(map_id):
        facts.append(f"seen there: {', '.join(state.people_seen[map_id])}")
    if state.heard_on.get(map_id):
        facts.append(f'heard there: "{state.heard_on[map_id][0]}"')
    return f" ({'; '.join(facts)})" if facts else ""


def _signs(state: AgentState, map_id: int) -> dict:
    return {tuple(map(int, k.split(","))): v for k, v in state.sign_texts.get(map_id, {}).items()}


def _map_line(state: AgentState, mid: int, full: bool = True) -> str:
    """One known map: name, visits, exits, and (full) who was seen/talked to, signs read, text heard."""
    m = state.memory.map(mid)
    tag = (f" {state.places[mid]}" if mid in state.places else "") + (" (start)" if mid == state.start_map else "")
    if not full:
        return f"map {mid}{tag}: entered {m.arrivals} times"
    exits = ", ".join(f"({x},{y}) {d} -> map {to}" for (x, y, d), (to, _, _) in sorted(m.warps.items()))
    facts = []
    if state.people_seen.get(mid):
        facts.append("seen here: " + ", ".join(state.people_seen[mid]))
    if state.sign_texts.get(mid):
        facts.append("signs: " + "; ".join(f'({x},{y}) "{t}"' for (x, y), t in sorted(_signs(state, mid).items())))
    if said := state.heard_on.get(mid, []):
        facts.append("heard here: " + " | ".join(f'"{t[:SHORT_TEXT]}"' for t in said))
    return (f"map {mid}{tag}: {len(m.visited)} cells walked, entered {m.arrivals} times; "
            f"exits: {exits or 'none found yet'}" + "".join(f"; {f}" for f in facts))


def maps_summary(state: AgentState, maps=None) -> str:
    """Lines for `maps` (default: every known map) in full; with `maps` given, the rest by name only."""
    known = list(state.memory.maps)
    if maps is None:
        return "\n".join(_map_line(state, mid) for mid in known)
    return "\n".join(_map_line(state, mid, mid in maps) for mid in known)


# Sections: each takes (obs, state, withheld) and returns text or "". The two views below choose and order them:
# slow-changing facts first, then the plan, then the current screen, then the latest results.

def _where(obs, state, withheld) -> str:
    n = obs.nav
    lines = [f"Mode: {obs.mode}"]
    if n.status != "unavailable":
        lines.append(f"Position: map {n.map_id}, x {n.x}, y {n.y}, facing {n.facing}")
    if obs.place_text:
        lines.append(f"Location (as the Town Map names it): {obs.place_text}")
    return "\n".join(lines)


def _battle(obs, state, withheld) -> str:
    n = obs.nav
    if n.in_battle not in ("wild", "trainer"):
        return ""
    names = [ln.text for ln in obs.screen.free_text] if obs.screen else []
    enemy = [pct for row, pct in (obs.screen.hp_bars if obs.screen else ()) if row < 9]  # enemy bar is the top one
    return (f"In a {n.in_battle} battle." + (f" On screen: {', '.join(names)}." if names else "")
            + (f" Enemy HP bar about {enemy[0]}% full." if enemy else ""))


def _party(obs, state, withheld) -> str:
    return ("Your party:\n" + "\n".join(m.line() for m in obs.party)) if obs.party else ""


def _arrival(obs, state, withheld) -> str:
    n = obs.nav
    if not (state and state.arrived and state.arrived[0] == n.map_id):
        return ""
    _, frm, at, x, y = state.arrived
    first = state.memory.map(n.map_id).arrivals <= 1
    return (f"You came onto map {n.map_id} from map {frm} at decision {at}, arriving at x {x}, y {y}"
            f" ({'first visit' if first else 'visited before'}). The exit you came through is right next to "
            f"that cell and only leads back to map {frm}: going through it is not progress.")


def _plan(obs, state, withheld) -> str:
    if not (state and state.plan):
        return ""
    return f"Current plan (from the planner, decision {state.plan_at}, {state.decisions - state.plan_at} decisions ago):\n{state.plan}"


def _maps_nearby(obs, state, withheld) -> str:
    """Picker: the current map and the maps its visible doors lead to."""
    if not (state and state.memory.maps):
        return ""
    here = obs.nav.map_id
    doors = set(door_targets(state, here).values()) if obs.screen_map is not None else set()
    shown = [mid for mid in state.memory.maps if mid == here or mid in doors]
    return ("Maps here and behind the doors you see:\n" + "\n".join(_map_line(state, mid) for mid in shown)) if shown else ""


def _maps_all(obs, state, withheld) -> str:
    """Planner: the current map and the MAPS_FULL most recently entered in full, the rest by name."""
    if not (state and state.memory.maps):
        return ""
    recent = sorted(state.memory.maps, key=lambda mid: state.entered_at.get(mid, 0))[-MAPS_FULL:]
    return "Maps you know:\n" + maps_summary(state, set(recent) | {obs.nav.map_id})


def _last_talk(obs, state, withheld) -> str:
    if not (state and state.last_talk and (state.decisions - state.last_talk["to"]) <= TALK_SHOWN_FOR):
        return ""
    t = state.last_talk
    again = f" You have now heard exactly this {t['times']} times." if t.get("times", 1) > 1 else ""
    return (f"Last conversation (decisions {t['from']}-{t['to']}, map {t['map']}), every page in order:"
            f"\n{t['text']}{again}")


def _talk_now(obs, state, withheld) -> str:
    return ("Conversation so far: " + " / ".join(state.talk)) if state and state.talk else ""


def _events(obs, state, withheld) -> str:
    return ("Recent events:\n" + "\n".join(state.events[-EVENTS_SHOWN:])) if state and state.events else ""


def _screen(obs, state, withheld) -> str:
    smap, n = obs.screen_map, obs.nav
    if smap is None:
        return ""
    parts = ["Screen (map cells you can see; @ you, . walkable, # blocked, D door/exit, S sign or thing to read, "
             "P person):\n" + smap.text()]
    if edge := _edges(smap):
        parts.append(edge)
    read = _signs(state, n.map_id) if state else {}
    if signs := smap.signs():
        parts.append("Signs on screen: " + "; ".join(
            f'({x},{y}) says "{read[(x, y)]}"' if (x, y) in read else f"({x},{y}) not read yet" for x, y in signs))
    if smap.looks:
        parts.append("People and objects on screen: " + "; ".join(
            f"({x},{y}) {look}" for (x, y), look in sorted(smap.looks.items())))
    used = door_targets(state, n.map_id) if state else {}
    back = state.arrived[1] if state and state.arrived and state.arrived[0] == n.map_id else None
    doors = [f"({x},{y}) " + (f"leads to map {used[(x, y)]}" + (" (you came out of it)" if used[(x, y)] == back else "")
                              + _about(state, used[(x, y)]) if (x, y) in used else "not used yet")
             for x, y in smap.doors() if (x, y) != (n.x, n.y)]
    if doors:
        parts.append("Doors/exits on screen: " + "; ".join(doors))
    return "\n".join(parts)


def _screen_text(obs, state, withheld) -> str:
    s, parts = obs.screen, []
    if s and s.dialogue:
        parts.append("Text box: " + " / ".join(ln.text.strip() for ln in s.dialogue.lines))
    if s:
        for m in s.menus:
            sel = m.options[m.selected] if m.selected is not None else "unknown"
            parts.append(f"Menu: {', '.join(m.options)} (cursor on: {sel})")
        if s.free_text:
            parts.append("Other text: " + " / ".join(ln.text for ln in s.free_text))
    return "\n".join(parts)


def _history(obs, state, withheld) -> str:
    return ("Recent actions:\n" + "\n".join(state.history[-HISTORY:])) if state and state.history else ""


def _withheld(obs, state, withheld) -> str:
    return (f"Not offered (already chosen {REPEAT_LIMIT} times here, exits per map, without getting anywhere new): "
            + "; ".join(withheld)) if withheld else ""


CHOOSE_SECTIONS = (("where", _where), ("battle", _battle), ("party", _party), ("arrival", _arrival),
                   ("plan", _plan), ("maps", _maps_nearby), ("last_talk", _last_talk), ("talk_now", _talk_now),
                   ("screen", _screen), ("screen_text", _screen_text), ("history", _history),
                   ("withheld", _withheld))
PLAN_SECTIONS = (("where", _where), ("battle", _battle), ("party", _party), ("maps", _maps_all),
                 ("arrival", _arrival), ("plan", _plan), ("events", _events), ("last_talk", _last_talk),
                 ("talk_now", _talk_now), ("screen", _screen), ("screen_text", _screen_text), ("history", _history))


def sections(obs: Observation, state: AgentState | None = None, role: str = "choose",
             withheld: list[str] = ()) -> list[tuple[str, str]]:
    """The non-empty (name, text) sections a role reads, in order."""
    chosen = PLAN_SECTIONS if role == "plan" else CHOOSE_SECTIONS
    return [(name, text) for name, fn in chosen if (text := fn(obs, state, withheld))]


def describe(obs: Observation, state: AgentState | None = None, withheld: list[str] = (), role: str = "choose") -> str:
    """The text a role reads about the current situation (see CHOOSE_SECTIONS / PLAN_SECTIONS)."""
    return "\n".join(text for _, text in sections(obs, state, role, withheld))


def sizes(parts: list[tuple[str, str]]) -> dict:
    """Characters per section, for the run log (where the prompt goes)."""
    return {name: len(text) for name, text in parts}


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
