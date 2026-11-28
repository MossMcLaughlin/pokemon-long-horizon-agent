"""What the models read: the system prompt, the situation text (`describe`), the grid screenshot, the request.

Everything here is written by code from allowed reads and memory; nothing here decides or presses anything.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from pokemon_agent import goals, journey
from pokemon_agent.environment import Observation
from pokemon_agent.memory import DELTAS
from pokemon_agent.models import image_part
from pokemon_agent.options import REPEAT_LIMIT, Option
from pokemon_agent.runner import Runner
from pokemon_agent.screen_map import STEPS
from pokemon_agent.screenshot import with_grid

if TYPE_CHECKING:
    from pokemon_agent.state import AgentState

HISTORY = 10
TRAIL_PICKER, TRAIL_PLANNER = 8, 15  # map visits shown
EVENTS_SHOWN = 20  # planner view
TALK_SHOWN_FOR = 12  # decisions the last conversation stays in the prompt
MAPS_FULL = 6  # planner view: maps shown in full besides the current one (most recently entered); the rest by place
PLACES_LISTED = 8  # planner view: places (Town Map names) whose other maps are listed one by one; older ones by name
HEARD_SHOWN = 4  # newest conversations in a map's full line (RUN009: Pewter City's line was 1,700 characters)
SHORT_TEXT = 70  # characters of each remembered conversation in the picker's map lines
PLAN_TEXT = 300  # ... and in the planner's (current map)
PLAN_TEXT_OTHER = 150  # ... and in the planner's other full map lines
STORY_SHOWN = 15
BATTLES_SHOWN = 5


def system_prompt(goal: str, max_tokens: int = 300) -> str:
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
            "ANSWER: followed by an action number, or ANSWER: GO x y (on the naming keyboard: ANSWER: NAME <letters>). "
            "If what you see contradicts the plan, or the plan is finished, add a last line REPLAN: and a few words. "
            f"Your reply is cut off after {max_tokens} tokens (about {int(max_tokens * 0.6)} words): a reply "
            "without its ANSWER line is wasted, so write the ANSWER line right after your one sentence.")


def _edges(smap) -> str:
    """Cells numbered below 0 lie past this map's top/left edge: reachable open ones are a way to the next area."""
    ways = []
    for direction, side in (("up", "north (y below 0)"), ("left", "west (x below 0)")):
        if cells := smap.off_map(direction):
            ways.append(f"{side} at " + ", ".join(f"({x},{y})" for x, y in cells))
    return ("Past this map's edge, the next area is open to the " + "; ".join(ways)
            + ". Walking onto those cells leaves this map.") if ways else ""


def _about(state: AgentState, map_id: int) -> str:
    """What code knows about a map a door leads to: its Town Map name, fully seen or not, who was seen and talked
    to, and the first thing heard there."""
    facts = [state.places[map_id]] if map_id in state.places else []
    if map_id in journey.home(state):
        facts.append("your home" + (", where you started" if map_id == state.start_map else ""))
    elif sign := journey.door_sign(state, map_id):
        facts.append(f'sign at its door: "{sign}"')
    if state.memory.map(map_id).fully_seen():
        facts.append("fully seen")
    elif state.memory.map(map_id).visited and "indoors" in state.places.get(map_id, ""):
        facts.append("not fully seen yet: parts of it were never on screen")
    if state.people_seen.get(map_id):
        facts.append("seen there: " + _seen_list(state, map_id))
    if state.heard_on.get(map_id):
        facts.append(f'heard there: "{state.heard_on[map_id][0]}"')
    return f" ({'; '.join(facts)})" if facts else ""


def _seen_list(state: AgentState, mid: int, skip=()) -> str:
    """People and objects remembered on a map: talked to or not, and where and when each was last on screen."""
    talked, where = state.talked.get(mid, []), state.last_seen.get(mid, {})
    out = []
    for p in state.people_seen.get(mid, []):
        if p in skip:
            continue
        tags = ["talked"] * (p in talked)
        if p in where:
            x, y, at = where[p]
            tags.append(f"last seen at ({x},{y}), #{at}")
        out.append(p + (f" ({'; '.join(tags)})" if tags else ""))
    return ", ".join(out)


def _unseen_here(state: AgentState, n) -> str:
    """Indoors: where walkable ground borders never-seen cells, by direction from the player ("up: x 4-5, y 7-8")."""
    m = state.memory.map(n.map_id)
    if "indoors" not in state.places.get(n.map_id, "") or m.fully_seen():
        return ""
    out = []
    for x0, y0, x1, y1 in m.unexplored():
        dx, dy = (x0 + x1) / 2 - n.x, (y0 + y1) / 2 - n.y
        way = ("up" if dy < 0 else "down") if abs(dy) >= abs(dx) else ("left" if dx < 0 else "right")
        out.append(f"{way}: " + (f"x {x0}-{x1}, y {y0}-{y1}" if (x0, y0) != (x1, y1) else f"({x0},{y0})"))
    return "; ".join(out)


def _sign_by(smap, door, read: dict) -> str:
    """The visible sign nearest a door (within 2 cells), which usually names the building."""
    near = [c for c in smap.signs() if max(abs(c[0] - door[0]), abs(c[1] - door[1])) <= 2]
    if not near:
        return ""
    c = min(near, key=lambda c: abs(c[0] - door[0]) + abs(c[1] - door[1]))
    return (f'; sign at ({c[0]},{c[1]}) says "{read[c]}"' if c in read
            else f"; sign at ({c[0]},{c[1]}) not read yet: reading it tells you what this is")


def _signs(state: AgentState, map_id: int) -> dict:
    return {tuple(map(int, k.split(","))): v for k, v in state.sign_texts.get(map_id, {}).items()}


def _to(state: AgentState, mid: int) -> str:
    """An exit's target: `map 0 (PALLET TOWN)` when it is an outdoor place (RUN006 test: with targets as bare
    numbers, the planner took Route 1's south edge for the way to Viridian City)."""
    return f"map {mid} ({state.places[mid].split(' (')[0]})" if journey.outdoors(state, mid) else f"map {mid}"


def _map_line(state: AgentState, mid: int, full: bool = True, chars: int = 0) -> str:
    """One known map: name, visits, exits, and (full) whether it is fully seen, who was seen and talked to, signs
    read, text heard (each conversation cut to `chars`, default SHORT_TEXT)."""
    m = state.memory.map(mid)
    tag = (f" {state.places[mid]}" if mid in state.places else "") + (
        " (your home, where you started)" if mid == state.start_map else " (your home)" if mid in journey.home(state)
        else f' (sign at its door: "{journey.door_sign(state, mid)}")' if journey.door_sign(state, mid) else "")
    if not full:
        return f"map {mid}{tag}: entered {m.arrivals} times"
    exits = ", ".join(f"door ({x + DELTAS[d][0]},{y + DELTAS[d][1]}) -> {_to(state, to)}" if m.seen.get(
        (x + DELTAS[d][0], y + DELTAS[d][1])) == "D" else f"({x},{y}) going {d} -> {_to(state, to)}"
        for (x, y, d), (to, _, _) in sorted(m.warps.items()))
    facts = ["fully seen"] if m.fully_seen() else []
    for d, cells in m.ways_off().items():
        span = ", ".join(str(c[0] if d in ("up", "down") else c[1]) for c in cells)
        where = {"up": "north at x", "down": "south at x", "left": "west at y", "right": "east at y"}[d]
        facts.append(f"the map continues {where} {span} (seen: walking off that edge leads to the next area)")
    if m.limits:
        facts.append("the map ends " + " and ".join(f"at {'y' if side == 'down' else 'x'} {v} to the "
                                                     f"{'south' if side == 'down' else 'east'}"
                                                     for side, v in sorted(m.limits.items()))
                     + " (past that is the next map)")
    if not m.fully_seen() and (gaps := m.unexplored()):
        facts.append("unseen ground borders what you have seen at " + "; ".join(
            f"x {x0}-{x1}, y {y0}-{y1}" if (x0, y0) != (x1, y1) else f"({x0},{y0})" for x0, y0, x1, y1 in gaps))
    if unused := state.memory.unused_doors(mid):
        facts.append("doors seen but never entered: " + ", ".join(f"({x},{y})" for x, y in unused))
    if far := sorted(c for c, k in m.unreached.items() if k >= 2):  # D-077: GO found no way there (RUN009: the
        # planner kept naming Viridian's gym door, which the picker was refused 6 times)
        facts.append("no way found to (walking there failed twice since you arrived): "
                     + ", ".join(f"({x},{y})" for x, y in far))
    if state.people_seen.get(mid):
        facts.append("seen here: " + _seen_list(state, mid)
                     + (": nobody and nothing else is here (people may have moved since)" if m.fully_seen() else ""))
    if state.sign_texts.get(mid):
        facts.append("signs: " + "; ".join(f'({x},{y}) "{t}"' for (x, y), t in sorted(_signs(state, mid).items())))
    if said := state.heard_on.get(mid, []):
        earlier = f" (and {len(said) - HEARD_SHOWN} earlier)" if len(said) > HEARD_SHOWN else ""
        facts.append("heard here: " + " | ".join(f'"{t[:chars or SHORT_TEXT]}"' for t in said[-HEARD_SHOWN:]) + earlier)
    span = ""
    if m.visited:  # how far you got each way (RUN010: walked Route 1 up to y 6, later planned "the way north is
        # blocked by a wall at y 32")
        xs, ys = [c[0] for c in m.visited], [c[1] for c in m.visited]
        span = f" (x {min(xs)}-{max(xs)}, y {min(ys)}-{max(ys)})"
    return (f"map {mid}{tag}: {len(m.visited)} cells walked{span}, entered {m.arrivals} times; "
            f"exits: {exits or 'none found yet'}" + "".join(f"; {f}" for f in facts))


def maps_summary(state: AgentState, maps=None, chars: int = 0, here=None, chars_here: int = 0) -> str:
    """Lines for `maps` (default: every known map) in full; with `maps` given, the rest grouped by place. Text heard
    is cut to `chars`, on map `here` to `chars_here`."""
    if maps is None:
        return "\n".join(_map_line(state, mid, True, chars) for mid in state.memory.maps)
    full = [_map_line(state, mid, True, chars_here if mid == here and chars_here else chars)
            for mid in state.memory.maps if mid in maps]
    return "\n".join(full + _places_brief(state, [mid for mid in state.memory.maps if mid not in maps]))


def _brief(state: AgentState, mid: int) -> str:
    """A map in a few words: `map 40 (sign at its door: "OAK POKéMON / RESEARCH LAB") x4`."""
    kind = "outdoors" if journey.outdoors(state, mid) else ""
    tag = ("your home" if mid in journey.home(state) else f'sign at its door: "{sign}"'
           if (sign := journey.door_sign(state, mid)) else kind)
    return f"map {mid}" + (f" ({tag})" if tag else "") + f" x{state.memory.map(mid).arrivals}"


def _places_brief(state: AgentState, mids: list[int]) -> list[str]:
    """Maps not shown in full, one line per place (Town Map name), the place entered most recently first; past
    PLACES_LISTED places only the names, so the list stays short however far the game goes."""
    by_place: dict[str, list[int]] = {}
    for mid in sorted(mids, key=lambda mid: -state.entered_at.get(mid, 0)):
        by_place.setdefault(state.places.get(mid, "unnamed place").split(" (")[0], []).append(mid)
    rows = [f"{place}: " + "; ".join(_brief(state, mid) for mid in group)
            for place, group in list(by_place.items())[:PLACES_LISTED]]
    if older := list(by_place)[PLACES_LISTED:]:
        rows.append("Earlier places: " + ", ".join(
            f"{place} ({len(by_place[place])} maps)" for place in older))
    return (["Other maps, by place (x = times entered):"] if rows else []) + rows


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
    used = (state.battle or {}).get("moves") if state else None
    from pokemon_agent.options import caught_note, wild_enemy, wild_level
    caught = caught_note(obs)
    shown = {ln.text.strip() for ln in obs.screen.free_text} if obs.screen else set()
    mine = next((m for m in obs.party if m.name in shown and m.hp > 0), None)
    level = wild_level(obs)
    levels = (f" Levels: {wild_enemy(obs)} L{level}" + (f", your {mine.name} L{mine.level}" if mine else "") + "."
              if level else "")
    return (f"In a {n.in_battle} battle." + (f" On screen: {', '.join(names)}." if names else "")
            + levels + (f" Pokédex: {caught}." if caught else "")
            + (f" Enemy HP bar about {enemy[0]}% full." if enemy else "")
            + (" Chosen so far this battle: " + ", ".join(f"{m} x{k}" for m, k in used.items()) + "." if used else ""))


def _battles(obs, state, withheld) -> str:
    """Planner view: code-written summaries of recent battles (what to learn from: LEARNED notes)."""
    if not (state and state.battles):
        return ""
    return "Recent battles (written by code from the battle text):\n" + "\n".join(state.battles[-BATTLES_SHOWN:])


def _party(obs, state, withheld) -> str:
    if not obs.party:
        return ""
    caught = f" Pokédex: {len(obs.owned)} species caught." if obs.owned else ""
    return (f"Your party ({len(obs.party)} of 6 places):{caught}\n" + "\n".join(m.line() for m in obs.party)
            + _care(obs, state) + _blackout(state))


def _blackout(state) -> str:
    """Where a blackout returns you, which every player learns early (D-111). RUN011 sessions 9 and 11: two blackouts
    past Pewter woke the party in Viridian, and each cost ~180 decisions back through the forest; it had walked past
    the Pewter and Route 4 Centers at full HP, so the return point never moved."""
    if not (state and state.last_center is not None):
        return ""
    place = state.places.get(state.last_center, "").split(" (")[0] or f"map {state.last_center}"
    return (f"\nIf your whole party faints, you wake at the last Pokémon Center whose nurse healed you: {place} "
            f"(map {state.last_center}). Being healed at a newer Center moves this point.")


HEALING = ("POTION", "ANTIDOTE", "HEAL", "AWAKENING", "REVIVE", "ETHER", "ELIXER", "FRESH WATER", "SODA POP", "LEMONADE")


def _care(obs, state) -> str:
    """When a Pokémon is low on HP (LOW_HP) or a move is out of PP: what can fix it, from what the agent has seen and
    holds (RUN009: walked on at 4/37 HP with BUBBLE at 0 PP; poisoned to a blackout)."""
    from pokemon_agent.state import LOW_HP
    live = [m for m in obs.party if m.level > 0]
    low = [f"{m.name} fainted" if m.hp == 0 else f"{m.name} {m.hp}/{m.max_hp} HP" for m in live if m.max_hp and m.hp / m.max_hp < LOW_HP]
    dry = [f"{name} 0 PP" for m in live for name, pp in m.moves if pp == 0]
    if not (low or dry):
        return ""
    fixes = []
    if state and (centers := sorted({state.places.get(mid, f"map {mid}").split(" (")[0] + f" (map {mid})"
                                     for mid, people in state.people_seen.items() if "nurse" in people})):
        fixes.append("Pokémon Centers you have been in (the nurse heals the whole party, HP and PP): "
                     + ", ".join(centers))
    far = journey.hops(state, obs.nav.map_id) if state else {}
    if state and (doors := [f"{state.places.get(mid, f'map {mid}').split(' (')[0]} (map {mid}) door ({x},{y})"
                            + (f", {far[mid]} map changes away" if mid in far else "")
                            for mid, m in sorted(state.memory.maps.items(), key=lambda i: far.get(i[0], 999))
                            for (x, y), w in sorted(m.labels.items()) if w == "POKé"]):
        # RUN011 session 10: at 17/66 HP in Mt. Moon the planner headed for Pewter's Center; ROUTE 4's, by the cave
        # mouth, had been on screen (D-110)
        fixes.append('Pokémon Center doors seen ("POKé" painted by the door): ' + ", ".join(doors))
    if state and (nearer := _nearer_center(state, far)):
        fixes.append(nearer)
    if items := [f"{name} x{qty}" for name, qty in obs.bag if any(h in name for h in HEALING)]:
        fixes.append("in your bag: " + ", ".join(items) + " (START, ITEM)")
    return "\nNeeds care: " + "; ".join(low + dry) + (". " + "; ".join(fixes) + "." if fixes else ".")


def _nearer_center(state, far: dict) -> str:
    """A heal goal that names a town whose Center is farther than another Center known (D-113). RUN011 sessions
    13-14: its own goal "Heal the party at the Viridian City Pokémon Center" kept the planner on a 7-map walk with
    ROUTE 4's Center 3 map changes away and listed first."""
    town = lambda mid: state.places.get(mid, "").split(" (")[0]
    known = {}  # town -> (map changes to its Center, where)
    for mid, people in state.people_seen.items():
        if "nurse" in people and mid in far and town(mid):
            known[town(mid)] = min(known.get(town(mid), (999, "")), (far[mid], f"{town(mid)} (map {mid})"))
    for mid, m in list(state.memory.maps.items()):
        for (x, y), w in m.labels.items():
            if w == "POKé" and mid in far and town(mid):
                known[town(mid)] = min(known.get(town(mid), (999, "")),
                                       (far[mid] + 1, f"{town(mid)} (map {mid}) door ({x},{y})"))
    if len(known) < 2:
        return ""
    best = min(known.values())
    for g in state.goals:
        if g["status"] in ("active", "open") and re.search(r"heal|center", g["text"], re.IGNORECASE):
            named = [t for t in known if t.lower() in g["text"].lower()]
            if named and all(known[t][0] > best[0] for t in named):
                t = named[0]
                return (f'your goal "{g["text"]}" names {t}\'s Center, about {known[t][0]} map changes away; '
                        f"{best[1]} is nearer, about {best[0]} (every Pokémon Center heals the same, and the "
                        "newest one that healed you is where a blackout returns you)")
    return ""


def _bag(obs, state, withheld) -> str:
    if obs.money is None and not obs.bag:
        return ""
    items = ", ".join(f"{name} x{qty}" for name, qty in obs.bag) or "empty"
    return f"Bag: {items}." + (f" Money: ¥{obs.money}." if obs.money is not None else "")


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
    """Planner view: its previous reply as written (it checks its EXPECT against the facts)."""
    if not (state and state.plan):
        return ""
    cut = ("\n(This reply was cut off at your length limit: everything after the cut was lost. Write a shorter "
           "reply.)" if state.plan_parts.get("cut_off") else "")
    return (f"Current plan (from the planner, decision {state.plan_at}, {state.decisions + 1 - state.plan_at} "
            f"decisions ago):\n{state.plan}{cut}")


def _plan_steps(obs, state, withheld) -> str:
    """Picker view: OBJECTIVE and PLAN (not the planner's SITUATION), and the plan's current move already matched to
    the option or answer that carries it out here (planner.current_move), or why it cannot be done here."""
    p = state.plan_parts if state else {}
    if not (p and (p.get("objective") or p.get("plan") or p.get("next"))):
        return _plan(obs, state, withheld)
    lines = [f"Plan (from the planner, decision {state.plan_at}, {state.decisions + 1 - state.plan_at} decisions ago):"]
    lines += [f"OBJECTIVE: {p['objective']}"] * bool(p.get("objective"))
    lines += [f"PLAN: {p['plan']}"] * bool(p.get("plan"))
    now, queue = p.get("now"), p.get("moves", [])
    if now and "answer" in now:
        lines.append(f"Planner's next move (step {now['step']} of {now['of']}): {now['cmd']} = {now['label']}: "
                     f"answer {now['answer']} unless what you see makes it wrong.")
    elif now:
        lines.append(f"Planner's next move (step {now['step']} of {now['of']}) {now['cmd']} is not possible here: "
                     f"{now['why']}. Choose what serves the OBJECTIVE, or add REPLAN:.")
    elif obs.mode != "overworld":
        pass  # the plan's walking moves wait until this screen is over
    elif queue and state.move_at >= len(queue):
        lines.append("The planner's moves are all done: continue toward the OBJECTIVE.")
    elif p.get("next"):
        lines.append(f"NEXT: {p['next']}")
    return "\n".join(lines)


def _goals(obs, state, withheld) -> str:
    return goals.describe(state, full=True) if state else ""


def _goals_short(obs, state, withheld) -> str:
    return goals.describe(state, full=False) if state else ""


def _notes(obs, state, withheld) -> str:
    """Planner view: every game note, numbered for FORGET; a note no recorded text supports is marked a guess."""
    if not (state and state.knowledge):
        return ""
    return ("Your game notes (lasting knowledge you wrote down as you learned it; numbered):\n"
            + "\n".join(f"{i}. {k['text']} (#{k['at']}" + ("" if k.get("checked") else
                                                         "; guess: no recorded text says this") + ")"
                        for i, k in enumerate(state.knowledge, 1)))


def _notes_checked(obs, state, withheld) -> str:
    """Picker view: only the notes backed by a quote from the game."""
    notes = [k for k in (state.knowledge if state else []) if k.get("checked")]
    return ("Your game notes (each backed by text you read in the game):\n"
            + "\n".join(f"- {k['text']}" for k in notes)) if notes else ""


RULED_OUT_PICKER = 3  # the picker sees the newest ones (RUN010: 1.1k of its 7.3k characters were the planner's 8)


def _ruled_out(obs, state, withheld, shown: int | None = None) -> str:
    if not (state and state.ruled_out):
        return ""
    rows = state.ruled_out[-shown:] if shown else state.ruled_out
    earlier = f"\n(and {len(state.ruled_out) - len(rows)} earlier)" if len(rows) < len(state.ruled_out) else ""
    return "Already ruled out, do not retry:\n" + "\n".join(f"- {r['text']} (#{r['at']})" for r in rows) + earlier


def _ruled_out_short(obs, state, withheld) -> str:
    return _ruled_out(obs, state, withheld, RULED_OUT_PICKER)


def _trail(obs, state, withheld) -> str:
    return journey.trail(state, TRAIL_PICKER) if state else ""


def _trail_long(obs, state, withheld) -> str:
    return journey.trail(state, TRAIL_PLANNER) if state else ""


def _story(obs, state, withheld) -> str:
    if not (state and state.story):
        return ""
    return "Story so far (written by code from what happened):\n" + "\n".join(state.story[-STORY_SHOWN:])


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
    return "Maps you know:\n" + maps_summary(state, set(recent) | {obs.nav.map_id}, PLAN_TEXT_OTHER, obs.nav.map_id,
                                              PLAN_TEXT)


def _last_talk(obs, state, withheld) -> str:
    if not (state and state.last_talk and (state.decisions - state.last_talk["to"]) <= TALK_SHOWN_FOR):
        return ""
    t = state.last_talk
    again = f" You have now heard exactly this {t['times']} times." if t.get("times", 1) > 1 else ""
    return (f"Last conversation (decisions {t['from']}-{t['to']}, map {t['map']}), every page in order:"
            f"\n{t['text']}{again}")


def _talk_now(obs, state, withheld) -> str:
    if not (state and state.talk):
        return ""
    return "Conversation so far: " + " / ".join(state.talk[-TALK_PAGES_SHOWN:]) + _talk_loop(state.talk)


TALK_PAGES_SHOWN = 30


def _talk_loop(talk: list) -> str:
    """Lines that came back within one conversation after answers (D-114). RUN011 session 16: "Delete an older move
    to make room for WITHDRAW?" NO, "Abandon learning WITHDRAW?" NO, and the first question again, 70 times."""
    lines = [p for p in talk if not p.startswith("(you chose")]
    again = max(((lines.count(p), p) for p in set(lines)), default=(0, ""))
    answers = [p[len("(you chose "):-1] for p in talk if p.startswith("(you chose")]
    if again[0] < 3 or not answers:
        return ""
    return (f'\nThis conversation is going round: "{again[1]}" has come back {again[0]} times, after your answers '
            f'{", ".join(answers[-6:])}. Giving the same answers brings the same lines back; read each question '
            "again: the other answer may be the way out.")


def _events(obs, state, withheld) -> str:
    return ("Recent events:\n" + "\n".join(state.events[-EVENTS_SHOWN:])) if state and state.events else ""


TERRAIN = {"~": "~ water (not walkable; SURF crosses it)", "T": "T small tree (blocks the way; CUT clears it)",
           "v": "v ledge (walking down into it jumps over it; one way, it cannot be climbed back)",
           "<": "< ledge (walking left into it jumps over it; one way)",
           ">": "> ledge (walking right into it jumps over it; one way)"}


def _terrain_legend(smap) -> str:
    """Legend for the special ground on this screen only (D-103)."""
    shown = [t for ch, t in TERRAIN.items() if ch in smap.cells.values()]
    if smap.surfing:
        shown = [TERRAIN_SURFING] + [t for t in shown if not t.startswith("~")]
    pairs = sorted({tuple(sorted([(x, y), (x + STEPS[d][0], y + STEPS[d][1])])) for x, y, d in smap.walls})
    if pairs:  # both cells look walkable, but the game allows no step between them (a raised floor's edge)
        shown.append("no step between these neighbouring cells, either way (an edge of raised ground): " + ", ".join(
            f"({a[0]},{a[1]})-({b[0]},{b[1]})" for a, b in pairs[:WALLS_SHOWN])
            + (f" and {len(pairs) - WALLS_SHOWN} more" if len(pairs) > WALLS_SHOWN else ""))
    return ("Also on screen: " + "; ".join(shown) + ".") if shown else ""


WALLS_SHOWN = 6


TERRAIN_SURFING = "~ water (you are surfing: you can move over it; stepping onto land gets off)"


def _screen(obs, state, withheld) -> str:
    smap, n = obs.screen_map, obs.nav
    if smap is None:
        return ""
    parts = ["Screen (map cells you can see; @ you, . walkable, , tall grass (walkable), # blocked, D door/exit, "
             "S sign or thing to read (not walkable: read it from a cell next to it), P person):\n" + smap.text()]
    if terrain := _terrain_legend(smap):
        parts.append(terrain)
    if grass := sorted(c for c in smap.grass if smap.cells.get(c) == "." or c == (n.x, n.y)):
        near = min(grass, key=lambda c: abs(c[0] - n.x) + abs(c[1] - n.y))
        parts.append(f"Tall grass on screen: {len(grass)} cells, nearest at ({near[0]},{near[1]}); wild Pokémon "
                     "appear as you walk through it" + (" (you are standing in it)" if (n.x, n.y) in smap.grass else "")
                     + ".")
    if edge := _edges(smap):
        parts.append(edge)
    read = _signs(state, n.map_id) if state else {}
    if signs := smap.signs():
        parts.append("Signs on screen: " + "; ".join(
            f'({x},{y}) says "{read[(x, y)]}"' if (x, y) in read else f"({x},{y}) not read yet" for x, y in signs))
    if smap.looks:
        talked = state.talked.get(n.map_id, []) if state else None
        parts.append("People and objects on screen: " + "; ".join(
            f"({x},{y}) {look}" + ("" if talked is None else " (talked to here before)"
                                   if look.split(",")[0] in talked else " (not talked to yet)")
            for (x, y), look in sorted(smap.looks.items())))
    if state and (more := _unseen_here(state, n)):
        # owner, after RUN008: inside buildings the agent talked to whoever was visible from the door and left;
        # Brock stands at the top of his gym, off screen from the door
        parts.append(f"This place goes on beyond what you have seen ({more}): that ground has never been on "
                     "screen, and people, items or exits there are not shown until you walk that way.")
    here = {look.split(",")[0] for look in smap.looks.values()}
    if state and (gone := _seen_list(state, n.map_id, skip=here)):
        parts.append("Seen on this map before but not on screen now (walk toward where they were to look): "
                     + gone)
    used = door_targets(state, n.map_id) if state else {}
    back = state.arrived[1] if state and state.arrived and state.arrived[0] == n.map_id else None
    doors = [f"({x},{y}) " + (f"leads to map {used[(x, y)]}" + (" (you came out of it)" if used[(x, y)] == back else "")
                              + _about(state, used[(x, y)]) if (x, y) in used else "not used yet")
             + (f"; {journey.painted(smap.labels[(x, y)])}" if (x, y) in smap.labels else _sign_by(smap, (x, y), read))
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


CHOOSE_SECTIONS = (("where", _where), ("battle", _battle), ("party", _party), ("bag", _bag),
                   ("goals", _goals_short), ("notes", _notes_checked), ("ruled_out", _ruled_out_short), ("trail", _trail), ("arrival", _arrival), ("plan", _plan_steps), ("maps", _maps_nearby),
                   ("last_talk", _last_talk), ("talk_now", _talk_now), ("screen", _screen),
                   ("screen_text", _screen_text), ("history", _history), ("withheld", _withheld))
PLAN_SECTIONS = (("where", _where), ("battle", _battle), ("party", _party), ("bag", _bag), ("story", _story),
                 ("goals", _goals), ("notes", _notes), ("battles", _battles), ("ruled_out", _ruled_out),
                 ("trail", _trail_long), ("maps", _maps_all), ("arrival", _arrival), ("plan", _plan),
                 ("events", _events), ("last_talk", _last_talk), ("talk_now", _talk_now), ("screen", _screen),
                 ("screen_text", _screen_text), ("history", _history))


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


def build_messages(context: str, options: list[Option], goal: str, image=None, max_tokens: int = 300) -> list[dict]:
    """The exact `choose` request: system prompt, then text (+ screenshot with grid when given)."""
    numbered = "\n".join(f"{i + 1}. {o.label}" for i, o in enumerate(options))
    text = f"{context}\n\nActions:\n{numbered}"
    content = [{"type": "text", "text": text}, image_part(image)] if image is not None else text
    return [{"role": "system", "content": system_prompt(goal, max_tokens)}, {"role": "user", "content": content}]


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
