"""What the models read: the system prompt, the situation text (`describe`), the grid screenshot, the request.

Everything here is written by code from allowed reads and memory; nothing here decides or presses anything.
"""

from __future__ import annotations

import re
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
EVENTS_SHOWN = 8
TALK_SHOWN_FOR = 12  # decisions the last conversation stays in the prompt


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


PLACE_WORDS = ("route", "city", "town", "center", "mart", "gym", "lab", "forest", "cave", "house")


def _unconfirmed(note: str, said: list[str]) -> str:
    """Flag a guessed place name that no text heard on that map supports."""
    heard = " ".join(said).lower()
    bad = [w for w in PLACE_WORDS if re.search(rf"\b{w}\b", note, re.IGNORECASE) and w not in heard]
    return " (place name not seen in any text on this map: unconfirmed)" if bad else ""


def _edges(smap) -> str:
    """Cells numbered below 0 lie past this map's top/left edge: reachable open ones are a way to the next area."""
    ways = []
    for axis, side in ((1, "north (y below 0)"), (0, "west (x below 0)")):
        cells = sorted(c for c, ch in smap.cells.items()
                       if c[axis] == -1 and ch == "." and smap.path(c, avoid_doors=True) is not None)
        if cells:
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


def maps_summary(state: AgentState) -> str:
    """One line per known map: name, walked cells, exits, who was seen, signs read, text heard, the planner's guess."""
    lines = []
    for mid, m in state.memory.maps.items():
        exits = ", ".join(f"({x},{y}) {d} -> map {to}" for (x, y, d), (to, _, _) in sorted(m.warps.items()))
        tag = (f" {state.places[mid]}" if mid in state.places else "") + (" (start)" if mid == state.start_map else "")
        said = state.heard_on.get(mid, [])
        if mid in state.map_notes:
            known = said + ([state.places[mid]] if mid in state.places else [])
            tag += f" [planner's guess: {state.map_notes[mid]}{_unconfirmed(state.map_notes[mid], known)}]"
        facts = []
        if state.people_seen.get(mid):
            facts.append(f"seen here: {', '.join(state.people_seen[mid])}")
        if state.sign_texts.get(mid):
            facts.append("signs: " + "; ".join(f'({x},{y}) "{t}"' for (x, y), t in sorted(_signs(state, mid).items())))
        if said:
            facts.append("heard here: " + " | ".join(f'"{t}"' for t in said))
        lines.append(f"map {mid}{tag}: {len(m.visited)} cells walked, entered {m.arrivals} times; "
                     f"exits: {exits or 'none found yet'}" + "".join(f"; {f}" for f in facts))
    return "\n".join(lines)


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
        parts.append("Maps you know:\n" + maps_summary(state))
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
        parts.append("Screen (map cells you can see; @ you, . walkable, # blocked, D door/exit, S sign or thing to read, P person):\n"
                     + obs.screen_map.text())
        if edge := _edges(obs.screen_map):
            parts.append(edge)
        if signs := obs.screen_map.signs():
            read = _signs(state, n.map_id) if state else {}
            parts.append("Signs on screen: " + "; ".join(
                f'({x},{y}) says "{read[(x, y)]}"' if (x, y) in read else f"({x},{y}) not read yet" for x, y in signs))
        if obs.screen_map.looks:
            parts.append("People and objects on screen: " + "; ".join(
                f"({x},{y}) {look}" for (x, y), look in sorted(obs.screen_map.looks.items())))
        used = door_targets(state, n.map_id) if state else {}
        back = state.arrived[1] if state and state.arrived and state.arrived[0] == n.map_id else None
        doors = [f"({x},{y}) " + (f"leads to map {used[(x, y)]}" + (" (you came out of it)" if used[(x, y)] == back else "")
                                  + _about(state, used[(x, y)]) if (x, y) in used else "not used yet")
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
