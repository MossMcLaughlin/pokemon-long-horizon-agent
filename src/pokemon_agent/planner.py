"""Planner (`plan` role): keeps the agent's chain of thought across decisions.

Called only when something changed (see `reason_to_plan`), never per step. It reads the planner view of the
context (prompt.PLAN_SECTIONS: all maps, a longer event journal, the map sketch, nearby places, progress) and
writes the plan the picker sees every turn. The plan is advice: it sends no input.
"""

from __future__ import annotations

import re

from pokemon_agent import goals
from pokemon_agent.state import conversations

PLAN_EVERY = 20  # backstop only: plans come from events (see reason_to_plan)
STUCK_AFTER = 3  # decisions in a row without a step or map change
STALLED_AFTER = 6  # decisions with no new cell, map or conversation (walking back and forth counts as stalled)
RETRY_AFTER = 3  # decisions to wait after a failed planner call (a slow or overloaded model) before trying again
REPLAN_MIN_GAP = 3  # a picker's REPLAN within this many decisions of the last plan is ignored
TALK_SETTLE = 2  # a conversation replans only after a decision with no new text (cutscenes: one plan, not one per box)
MAX_PLAN_CHARS = 1400
PARTS = ("CHECK", "SITUATION", "OBJECTIVE", "PLAN", "NEXT", "EXPECT", "GOALS", "LEARNED", "FORGET", "RULED OUT")
LISTS = ("LEARNED", "FORGET", "RULED OUT")  # may appear several times
NOTES_MAX = 20  # the agent's own game notes (LEARNED)
RULED_OUT_MAX = 8


def limit_words(max_tokens: int) -> int:
    """Words that fit in `max_tokens` (Pokémon text is full of coordinates and names: ~0.6 words per token)."""
    return int(max_tokens * 0.6)


def system_prompt(goal: str, max_tokens: int = 1000) -> str:
    return (f"You are the planner for an agent playing Pokémon Blue on a Game Boy. Goal: {goal}. "
            "You never press buttons. An action picker reads your plan every turn and chooses moves: it can "
            "walk straight to a cell (GO x y), talk to a person or read a sign (TALK x y), explore a direction, "
            "use known exits, and press buttons. Map numbers are arbitrary ids: a new number can be another room "
            "of the same building. Use what you know about how Pokémon Blue is played, but trust the facts below "
            "about where you are. Your previous plan is your own earlier guess and may be wrong: check it against "
            "the facts written by code (the Town Map location, who was seen and talked to in each building, what "
            "signs and people said, whether a map is fully seen) and correct it when they disagree. "
            "Reply in this order:\n"
            "CHECK: yes / no / unknown: did your previous EXPECT happen? Name the fact that shows it.\n"
            "SITUATION: one or two sentences on where the player is and what has happened.\n"
            "OBJECTIVE: one line, the next step toward your active goal. Repeat it unchanged unless it was achieved "
            "or disproved.\n"
            "PLAN: one to three short numbered steps, each starting with its move when it has one (GO x y, TALK x y, "
            "EXPLORE up/down/left/right, EXIT x y) and a few words; the picker carries the moves out in order. Nobody "
            "can stand on a person, sign or object: TALK x y walks next to it, faces it and presses A.\n"
            "NEXT: one of GO x y | TALK x y | EXPLORE up/down/left/right | EXIT x y, or a short sentence if none "
            "fits.\n"
            "EXPECT: one line: what should be seen or happen if this plan is right.\n"
            "GOALS (last, after EXPECT): your whole to-do list, one short line per goal in the order you mean to "
            "try them: '- <status>: <goal>', adding ' | <note>' only for a new or changed note and ' | tried: "
            "<approach>; <approach>' only for approaches new since your last plan. Code keeps every goal's notes and "
            "earlier tried approaches and shows them to you under it: never copy them. Statuses: active (the one you "
            "pursue now), open (to try later), done, checked (you looked and it was not there), blocked (the way is "
            "closed for now), dropped (forget it). Copy a goal's wording exactly to keep it (new wording is a new "
            "goal). A finished goal gets the status done, and the next goal becomes active. A checked or blocked goal "
            "is shown as worth trying again once something has changed.\n"
            "When CHECK is no, add RULED OUT: <up to 12 words> naming the guess that was wrong (it is kept and shown "
            "as 'do not retry'). Optional: LEARNED: <up to 20 words> | because: \"<words quoted exactly from a "
            "conversation, sign or battle text you read>\" for lasting game knowledge (who someone is, how "
            "something works, a battle lesson); a note without a matching quote is kept only as a guess. "
            "FORGET: <note number> drops one of your game notes that turned out wrong. "
            "If what you are looking for is not where you expected, go where you have not been yet (ground never seen, "
            "exits never used, ways out of town) instead of revisiting places that are fully seen. "
            "Trust the Screen grid and the code-written facts over guesses. "
            f"Length: your reply is cut off after {max_tokens} tokens (about {limit_words(max_tokens)} words) and "
            "everything after the cut is lost, so stay well under that: short sentences, no repeated facts.")


def reason_to_plan(state, n: int, pending: dict | None = None, resumed: bool = False) -> str | None:
    """Why the planner should run before decision `n`, or None. `pending` holds events seen since the last plan
    (kind -> reason text: item, replan, talk, battle, party, new_map), in that priority order."""
    pending = pending or {}
    if state.plan_failed_at and n - state.plan_failed_at < RETRY_AFTER:
        return None
    if not state.plan:
        return "start of run"
    if resumed:
        return "the run was resumed from a checkpoint (check the old plan against the facts)"
    for kind in ("item", "replan", "talk", "battle", "party", "new_map", "moves"):
        if kind in pending and (kind not in ("talk", "item") or not state.last_talk
                                or n - state.last_talk["to"] >= TALK_SETTLE) and not (kind == "item" and state.talk):
            return pending[kind]
    if n - state.plan_at >= REPLAN_MIN_GAP and (why := goals.stuck(state, n)):
        return why
    if state.goals and goals.needs_goals(state) and n - state.plan_at >= REPLAN_MIN_GAP:
        return "none of your goals is active or open any more (done, checked or blocked): update your goals"
    if n - state.stall_since >= STALLED_AFTER and n - state.plan_at >= STALLED_AFTER:
        return f"nothing new reached for {n - state.stall_since} decisions (no new cell, map or conversation)"
    if state.no_progress >= STUCK_AFTER and n - state.plan_at >= STUCK_AFTER:
        return f"{state.no_progress} decisions in a row without moving"
    if n - state.plan_at >= PLAN_EVERY:
        return f"{PLAN_EVERY} decisions since the last plan"
    return None


def parse(reply: str) -> dict:
    """The reply's parts by name (lower case keys, e.g. "ruled_out"); LEARNED/FORGET/RULED OUT as lists.
    Tolerant: a missing part is "" (or []), lines before any part are ignored, PLAN keeps its step lines."""
    out = {k.lower().replace(" ", "_"): [] if k in LISTS else "" for k in PARTS}
    key = None
    pattern = re.compile(r"^\s*\**\s*(" + "|".join(PARTS) + r")\s*\**\s*:\s*(.*)$", re.IGNORECASE)
    for line in (reply or "").splitlines():
        m = pattern.match(line)
        if m:
            key = m.group(1).upper()
            name = key.lower().replace(" ", "_")
            if key in LISTS:
                out[name].append(m.group(2).strip())
            else:
                out[name] = m.group(2).strip()
        elif key and key not in LISTS and line.strip():
            name = key.lower().replace(" ", "_")
            out[name] = (out[name] + "\n" + line.strip()).strip()
    return out


NEXT_COMMAND = re.compile(r"^(GO|TALK|EXIT)[^\d-]*(-?\d+)[^\d-]+(-?\d+)|^EXPLORE\s+(up|down|left|right)\b",
                          re.IGNORECASE)
COMMAND = re.compile(r"\b(GO|TALK|EXIT)\s*(?:x\s*)?\(?\s*(-?\d+)\s*,?\s*(?:y\s*)?(-?\d+)\s*\)?|\bEXPLORE\s+(up|down|left|right)\b")


def moves(parts: dict) -> list[str]:
    """The plan as a queue of moves the picker can carry out: NEXT, then each PLAN step that names a command
    (upper case GO/TALK/EXIT x y or EXPLORE dir, so prose like "go to the lab" is not one), without repeats."""
    out = []
    for text in [parts.get("next", "")] + (parts.get("plan", "") or "").splitlines():
        for m in COMMAND.finditer(text):
            cmd = f"EXPLORE {m.group(4)}" if m.group(4) else f"{m.group(1)} {m.group(2)} {m.group(3)}"
            if cmd not in out:
                out.append(cmd)
    return out


def current_cmd(state) -> str:
    """The plan's current move command, or "" when the plan has none left."""
    queue = state.plan_parts.get("moves", [])
    return queue[state.move_at] if state.move_at < len(queue) else ""


def current_move(state, options: list, obs, memory) -> dict | None:
    """The plan's current move resolved against what can be done now: {"cmd", "step", "of", "key", "answer",
    "label"} when it is possible here, with "why" instead of key/answer/label when it is not. None when the plan
    has no moves or they are all done."""
    queue = state.plan_parts.get("moves", [])
    if state.move_at >= len(queue):
        return None
    cmd = queue[state.move_at]
    out = {"cmd": cmd, "step": state.move_at + 1, "of": len(queue)}
    opt, why = next_option(cmd, options, obs, memory)
    if opt is None:
        return out | {"why": why or "it is not a command the picker can carry out"}
    if opt in options:
        answer = f"ANSWER: {options.index(opt) + 1}"
    elif opt.kind in ("go", "talk"):
        answer = f"ANSWER: {opt.kind.upper()} {opt.target[0]} {opt.target[1]}"
    else:
        return out | {"why": "it is not among the actions here"}
    return out | {"key": [opt.kind, opt.arg, list(opt.target)], "answer": answer, "label": opt.short}


def next_option(next_text: str, options: list, obs, memory):
    """(Option, "") when NEXT is a command the picker could carry out here, (None, why) when it is refused,
    (None, "") when NEXT is a plain sentence. Uses the same checks as the picker's own answers."""
    from pokemon_agent.options import resolve

    m = NEXT_COMMAND.match((next_text or "").strip())
    if not m:
        return None, ""
    if m.group(4):
        found = [o for o in options if o.kind == "explore" and o.arg == m.group(4).lower()]
        return (found[0], "") if found else (None, f"explore {m.group(4).lower()} is not offered here "
                                                     "(nothing new to see that way)")
    verb, cell = m.group(1).upper(), (int(m.group(2)), int(m.group(3)))
    if verb == "EXIT":
        found = [o for o in options if o.kind == "warp" and tuple(o.target[:2]) == cell]
        if found:
            return found[0], ""
        here = obs.nav.map_id
        elsewhere = sorted({mid for mid, m in memory.maps.items() for (x, y, _) in m.warps if (x, y) == cell
                            and mid != here}) if memory is not None else []
        if elsewhere and not any((x, y) == cell for (x, y, _) in memory.map(here).warps):
            return None, (f"the known exit at x {cell[0]}, y {cell[1]} is on map {elsewhere[0]}, and you are on map "
                          f"{here}")
        verb = "GO"  # an exit not used yet: walking onto it is the same as GO
    return resolve(f"ANSWER: {verb} {cell[0]} {cell[1]}", options, obs, memory)


BECAUSE = re.compile(r"\s*\|?\s*because\s*:?\s*(.*)$", re.IGNORECASE)


def _words(text: str) -> str:
    return " ".join(re.sub(r"[^\w']+", " ", text.lower()).split())


def supported(state, quote: str) -> bool:
    """True if `quote` (two words or more; case, spacing and punctuation ignored) is in text the code recorded."""
    q = _words(quote)
    return len(q.split()) >= 2 and any(q in _words(t) for t in state.heard)


def apply_notes(state, parts: dict, n: int, map_id) -> None:
    """Keep the planner's lasting notes: LEARNED (game notes, numbered for FORGET; `checked` when the quote after
    "because:" is in recorded game text, otherwise a guess) and RULED OUT lines."""
    for k in sorted({int(x) for f in parts["forget"] for x in re.findall(r"\d+", f)}, reverse=True):
        if 1 <= k <= len(state.knowledge):
            del state.knowledge[k - 1]
    for line in parts["learned"]:
        m = BECAUSE.search(line)
        quote = m.group(1).strip().strip('"\u201c\u201d\'') if m else ""
        text = " ".join((line[:m.start()] if m else line).split()[:20]).rstrip(" |")
        if text and all(text.lower() != k["text"].lower() for k in state.knowledge):
            state.knowledge.append({"text": text, "at": n, "map": map_id, "quote": quote,
                                    "checked": supported(state, quote)})
    del state.knowledge[:-NOTES_MAX]
    expected = (state.plan_parts or {}).get("expect", "")
    if parts["check"].lower().startswith("no") and not parts["ruled_out"] and expected:  # the planner often omits it
        parts["ruled_out"] = [f'expected "{" ".join(expected.split()[:16])}": it did not happen']
    for text in parts["ruled_out"]:
        text = " ".join(text.split()[:24])
        if text and all(text.lower() != r["text"].lower() for r in state.ruled_out):
            state.ruled_out.append({"text": text, "at": n})
    del state.ruled_out[:-RULED_OUT_MAX]


def note_refused(state, cmd: str, why: str, n: int) -> None:
    """The plan's first move was refused by code (unreachable, nothing there): a ruled-out line the planner sees next
    time, so it does not plan the same move again (RUN011: "GO 12 29" planned 11 times, refused every time)."""
    text = " ".join(f"{cmd}: refused, {why}".split()[:24])
    if all(text.lower() != r["text"].lower() for r in state.ruled_out):
        state.ruled_out.append({"text": text, "at": n})
    del state.ruled_out[:-RULED_OUT_MAX]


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
            "maps": sorted(state.memory.maps), "talks": conversations(state), "decision": state.decisions}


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
                                "S sign, ~ water (SURF), T small tree (CUT), v < > ledge (jumped that way, one way), "
                                "? never seen):\n" + sketch))
    if nearby:
        parts.append(("nearby", nearby))
    if progress := progress_since(state):  # the previous plan itself is in the context ("Current plan")
        parts.append(("progress", progress))
    if not state.knowledge:  # the notes section is empty, so nothing else reminds the planner it can keep notes
        parts.append(("notes", "You have no game notes yet. Add a LEARNED line (with its because: quote) for "
                               "anything worth remembering for the rest of the game."))
    return parts


def user_message(context: str, state, reason: str, nearby: str = "", sketch: str = "") -> str:
    """The planner's request text around an already built context (used by tools/model_probe)."""
    parts = extra_sections(state, reason, nearby, sketch)
    return "\n\n".join([parts[0][1], context] + [t for _, t in parts[1:]])


def clean(reply: str) -> str:
    return reply.strip()[:MAX_PLAN_CHARS]
