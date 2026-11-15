"""Planner (`plan` role): keeps the agent's chain of thought across decisions.

Called only when something changed (see `reason_to_plan`), never per step. It reads the planner view of the
context (prompt.PLAN_SECTIONS: all maps, a longer event journal, the map sketch, nearby places, progress) and
writes the plan the picker sees every turn. The plan is advice: it sends no input.
"""

from __future__ import annotations


PLAN_EVERY = 8
STUCK_AFTER = 3
RETRY_AFTER = 3  # decisions to wait after a failed planner call (a slow or overloaded model) before trying again
MAX_PLAN_CHARS = 900


def system_prompt(goal: str) -> str:
    return (f"You are the planner for an agent playing Pokémon Blue on a Game Boy. Goal: {goal}. "
            "You never press buttons. An action picker reads your plan every turn and chooses moves: it can "
            "walk straight to a grid cell it sees on screen (GO x y), explore a direction, use known exits, and "
            "press buttons. Map numbers are arbitrary ids: a new number can be another room of the same "
            "building. Use what you know about how Pokémon Blue is played, but trust the facts below about "
            "where you are. Your previous plan is your own earlier guess and may be wrong: check it against the "
            "facts written by code (the Town Map location, who was seen in each building, what signs and people "
            "said) and correct it when they disagree. Reply with exactly three parts:\n"
            "SITUATION: one or two sentences on where the player is and what has happened so far.\n"
            "PLAN: one to three short numbered steps toward the goal.\n"
            "NEXT: the single immediate target for the picker, as concrete as possible (a direction, a known "
            "exit, or grid x y of something seen).\n"
            "Trust the Screen grid and the code-written facts over guesses. Stay under 120 words.")


def reason_to_plan(state, n: int, map_changed: bool, talked: bool = False, resumed: bool = False) -> str | None:
    """Why the planner should run before decision `n`, or None."""
    if state.plan_failed_at and n - state.plan_failed_at < RETRY_AFTER:
        return None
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


def extra_sections(state, reason: str, nearby: str = "", sketch: str = "") -> list[tuple[str, str]]:
    """The planner's own sections: why it is asked (first), then the map sketch, nearby places, plan progress."""
    parts = [("why", f"Why you are asked now: {reason}.")]
    if sketch:
        parts.append(("sketch", "Everything you have seen of this map (@ you, . walkable, # blocked, D door/exit, "
                                "S sign, ? never seen):\n" + sketch))
    if nearby:
        parts.append(("nearby", nearby))
    if progress := progress_since(state):  # the previous plan itself is in the context ("Current plan")
        parts.append(("progress", progress))
    return parts


def user_message(context: str, state, reason: str, nearby: str = "", sketch: str = "") -> str:
    """The planner's request text around an already built context (used by tools/model_probe)."""
    parts = extra_sections(state, reason, nearby, sketch)
    return "\n\n".join([parts[0][1], context] + [t for _, t in parts[1:]])


def clean(reply: str) -> str:
    return reply.strip()[:MAX_PLAN_CHARS]
