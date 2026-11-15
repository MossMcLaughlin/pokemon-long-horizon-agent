"""Planner (`plan` role): keeps the agent's chain of thought across decisions.

Called only when something changed (run start, a new conversation, a map entered for the first time, every
PLAN_EVERY decisions, or
after STUCK_AFTER decisions without progress), never per step. It reads the same facts as
the action picker plus a longer event journal and the picker's own recent observations,
and writes a short SITUATION / PLAN / NEXT text that the picker sees every turn.
The plan is advice: it sends no input and is not validated as a fact.
"""

from __future__ import annotations

import re

PLAN_EVERY = 8
STUCK_AFTER = 3
MAX_PLAN_CHARS = 900


def system_prompt(goal: str) -> str:
    return (f"You are the planner for an agent playing Pokémon Blue on a Game Boy. Goal: {goal}. "
            "You never press buttons. An action picker reads your plan every turn and chooses moves: it can "
            "walk straight to a grid cell it sees on screen (GO x y), explore a direction, use known exits, and "
            "press buttons. Map numbers are arbitrary ids: a new number can be another room of the same "
            "building. Use what you know about how Pokémon Blue is played, but trust the facts below about "
            "where you are. Reply with exactly four parts:\n"
            "SITUATION: one or two sentences on where the player is and what has happened so far.\n"
            "PLAN: one to three short numbered steps toward the goal.\n"
            "NEXT: the single immediate target for the picker, as concrete as possible (a direction, a known "
            "exit, or grid x y of something seen).\n"
            "MAP NOTES: one line per map you can describe from what was actually seen, as `<map number> = "
            "<short description>` (e.g. `5 = upstairs room of my house`). The Location line and Maps you know give "
            "each map's Town Map name; indoor maps share the name of their town, so say which room or building it "
            "is. Your earlier notes are not facts: rewrite any note the facts contradict.\n"
            "Trust the Screen grid and the screenshot over guesses. Stay under 150 words.")


def reason_to_plan(state, n: int, map_changed: bool, talked: bool = False, resumed: bool = False) -> str | None:
    """Why the planner should run before decision `n`, or None."""
    if not state.plan:
        return "start of run"
    if resumed:
        return "the run was resumed from a checkpoint (check the old plan against the facts)"
    if talked:
        return "a new conversation just ended (read it: it may change the plan)"
    if map_changed:
        return "arrived on a map for the first time"
    if n - state.plan_at >= PLAN_EVERY:
        return f"{PLAN_EVERY} decisions since the last plan"
    if state.no_progress >= STUCK_AFTER and n - state.plan_at >= STUCK_AFTER:  # at most once per STUCK_AFTER
        return f"{state.no_progress} decisions in a row without moving"
    return None


NEARBY_RADIUS = 4  # Town Map grid cells
NEARBY_MAX = 8


def nearby_places(rom_path, place) -> str:
    """Outdoor places near `place` on the Town Map, nearest first: what a player sees on the map (A13).
    Positions only; the map says nothing about which way is open or what must happen first."""
    if rom_path is None or place is None:
        return ""
    from pokemon_agent.rom_profile import town_map

    outdoor, _ = town_map(rom_path)
    seen, rows = {place.name}, []
    for p in sorted(outdoor, key=lambda p: abs(p.x - place.x) + abs(p.y - place.y)):
        dx, dy = p.x - place.x, p.y - place.y
        if p.name in seen or max(abs(dx), abs(dy)) > NEARBY_RADIUS:
            continue
        seen.add(p.name)
        way = " ".join(f"{abs(v)} {w}" for v, w in ((-dy, "north"), (dy, "south"), (dx, "east"), (-dx, "west")) if v > 0)
        rows.append(f"{p.name} ({way})")
    return (f"Town Map around {place.name} (grid squares): " + "; ".join(rows[:NEARBY_MAX])) if rows else ""


def progress_mark(state) -> dict:
    """What has been reached so far: compared at the next plan to say whether the plan is working."""
    return {"cells": sum(len(m.visited) for m in state.memory.maps.values()),
            "maps": sorted(state.memory.maps), "talks": len(state.heard), "decision": state.decisions}


def progress_since(state) -> str:
    """Code-written: what the previous plan achieved (new cells walked, new maps, new conversations)."""
    was = state.plan_mark
    if not state.plan or not was:
        return ""
    now = progress_mark(state)
    new_maps = [m for m in now["maps"] if m not in was["maps"]]
    gains = [f"{now['cells'] - was['cells']} new cells walked",
             f"new maps entered: {', '.join(map(str, new_maps))}" if new_maps else "no new map",
             f"{now['talks'] - was['talks']} new conversations"]
    stalled = now["cells"] == was["cells"] and not new_maps and now["talks"] == was["talks"]
    return (f"Since your previous plan ({now['decision'] - was['decision']} decisions ago): {'; '.join(gains)}."
            + (" Nothing new was reached: that plan is not working, so change it." if stalled else ""))


def user_message(context: str, state, reason: str, nearby: str = "", sketch: str = "") -> str:
    parts = [f"Why you are asked now: {reason}.", context] + ([nearby] if nearby else [])
    if sketch:
        parts.append("Everything you have seen of this map (@ you, . walkable, # blocked, D door/exit, "
                     "S sign, ? never seen):\n" + sketch)
    if state.plan:
        parts.append(f"Your previous plan (decision {state.plan_at}):\n{state.plan}")
        if progress := progress_since(state):
            parts.append(progress)
    if state.notes:
        parts.append("What the action picker said it saw, most recent last:\n" + "\n".join(state.notes[-5:]))
    return "\n\n".join(parts)


def map_notes(reply: str) -> dict[int, str]:
    """`<n> = <description>` lines after MAP NOTES:, as {n: description}."""
    _, _, tail = reply.partition("MAP NOTES:")
    out = {}
    for m in re.finditer(r"(?:map\s*)?(\d+)\s*[=:]\s*(.+)", tail, re.IGNORECASE):
        out[int(m.group(1))] = m.group(2).strip().strip("`")[:80]
    return out


def clean(reply: str) -> str:
    return reply.strip()[:MAX_PLAN_CHARS]
