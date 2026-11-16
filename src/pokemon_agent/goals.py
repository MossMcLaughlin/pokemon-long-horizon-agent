"""Goals: the agent's to-do list, so it knows what it is trying to do and what it already tried.

The planner adds goals when it learns of something to do (Mom: "PROF.OAK, next door, is looking for you" -> find
Prof. Oak) and marks them: ACTIVE (pursued now), DONE, CHECKED (looked, it was not there: "Oak's lab: no Oak"),
BLOCKED (the way is closed for now: "road north: an old man blocks it"). Code keeps the list, adds one generic goal
(explore), and records the progress level (`state.progress`, counted by code: new story lines and evidence) at which a
goal was checked or blocked. When progress has been made since, the goal is shown as worth trying again with what
changed ("since then: bag gained OAK's PARCEL"). Goals are the model's own; code never writes a story step.
"""

from __future__ import annotations

import re

EXPLORE = "Explore: go where you have not been yet (ground never seen, doors never entered, new areas) and talk to people"
STATUSES = ("active", "open", "checked", "blocked", "done")
GOALS_MAX = 12  # done goals are dropped first when the list is full
SINCE_SHOWN = 3  # progress lines shown under a checked/blocked goal
COMMANDS = ("GOAL", "ACTIVE", "DONE", "CHECKED", "BLOCKED")  # planner reply lines (planner.LISTS)
BECAUSE = re.compile(r"\s*\|?\s*because\s*:?\s*(.*)$", re.IGNORECASE)


def ensure(state) -> None:
    """The list always has the generic explore goal (id 0), and one goal is active."""
    if not any(g["id"] == 0 for g in state.goals):
        state.goals.insert(0, _goal(0, EXPLORE, "always: when nothing else is known, explore", 0, state.progress))
    if not any(g["status"] == "active" for g in state.goals):
        nxt = next((g for g in state.goals if g["status"] == "open" and g["id"]), None)
        (nxt or _by_id(state, 0))["status"] = "active"


def _goal(gid: int, text: str, why: str, n: int, level: int) -> dict:
    return {"id": gid, "text": text, "why": why, "status": "open", "at": n, "since": n, "level": level, "note": ""}


def _by_id(state, gid: int) -> dict | None:
    return next((g for g in state.goals if g["id"] == gid), None)


def _set(state, g: dict, status: str, n: int, note: str = "") -> None:
    if status == "active":
        for other in state.goals:
            if other["status"] == "active":
                other["status"] = "open"
    g.update(status=status, since=n, level=state.progress, note=note or g["note"])


def apply(state, parts: dict, n: int) -> None:
    """Apply the planner's GOAL / ACTIVE / DONE / CHECKED / BLOCKED lines (`planner.parse` lists)."""
    for line in parts.get("goal", []):
        m = BECAUSE.search(line)
        text = " ".join((line[:m.start()] if m else line).split()[:20]).rstrip(" |")
        why = m.group(1).strip().strip('"“”') if m else ""
        if text and all(text.lower() != g["text"].lower() for g in state.goals):
            gid = max((g["id"] for g in state.goals), default=0) + 1
            state.goals.append(_goal(gid, text, why, n, state.progress))
    for status, key in (("done", "done"), ("checked", "checked"), ("blocked", "blocked"), ("active", "active")):
        for line in parts.get(key, []):
            m = re.match(r"\s*\[?(\d+)\]?\s*[:.,-]?\s*(.*)", line)
            g = _by_id(state, int(m.group(1))) if m else None
            if g is None or (g["id"] == 0 and status == "done"):  # exploring is never finished
                continue
            _set(state, g, status, n, " ".join(m.group(2).split()[:16]))
    done = [g for g in state.goals if g["status"] == "done"]
    while len(state.goals) > GOALS_MAX and done:
        state.goals.remove(done.pop(0))
    ensure(state)


def changed_since(state, g: dict) -> list[str]:
    """Code-written progress after the goal was checked or blocked (story lines and evidence, newest last)."""
    if state.progress <= g["level"]:
        return []
    lines = [s for s in state.story if _decision(s) > g["since"]]
    lines += [f"#{e['at']} {e['text']}" for e in state.evidence if e["at"] > g["since"]]
    return sorted(set(lines), key=_decision)[-SINCE_SHOWN:] or ["something new happened"]


def _decision(line: str) -> int:
    m = re.match(r"#(\d+)", line)
    return int(m.group(1)) if m else 0


def describe(state, full: bool = True) -> str:
    """Planner view (`full`): every goal with its status and history. Picker view: the active goal, plus what is
    checked or blocked (so it does not walk back into it) unless something changed since."""
    if not state.goals:
        return ""
    order = sorted(state.goals, key=lambda g: (STATUSES.index(g["status"]), g["id"]))
    rows = []
    for g in order:
        if not full and g["status"] in ("open", "done"):
            continue
        row = f"[{g['id']}] {g['status'].upper()}: {g['text']}"
        if g["note"]:
            row += f" ({g['note']})"
        if full and g["why"] and g["id"]:
            row += f' because: "{g["why"]}"'
        if g["status"] in ("checked", "blocked"):
            since = changed_since(state, g)
            row += (f" [at #{g['since']}; changed since: {'; '.join(since)}: worth trying again]" if since
                    else f" [at #{g['since']}; nothing has changed since: do not retry yet]")
        elif full and g["status"] != "done":
            row += f" [since #{g['since']}]"
        rows.append(row)
    head = "Goals (your to-do list; the planner keeps it):" if full else "Goals:"
    return head + "\n" + "\n".join(rows) if rows else ""
