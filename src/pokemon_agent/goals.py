"""Goals: the agent's own to-do list, so it knows what it is trying to do and what it already tried.

Every goal is the agent's: the planner writes its whole list in a required GOALS section of each reply, one goal per
line, in the order it means to try them, each with a status: active (pursued now, one at a time), open (to try later),
done, checked (looked, it was not there), blocked (the way is closed for now), dropped (forget it). Code writes no
goal. It keeps the list between plans, matches each line to the goal it already holds by wording (models number lines
by position, so numbers mean nothing), records the decision and the progress level (`state.progress`, counted by
code: new story lines and evidence) whenever a status changes, and shows a checked or blocked goal as worth trying
again once progress was made after it, with what changed. The reply's list is the agent's current list: goals it no
longer mentions are dropped, except checked and blocked ones (their history is kept). When the active goal is done,
checked or blocked, the next open goal in the agent's order becomes active; with none left, the planner is asked for
new goals (`needs_goals`).
"""

from __future__ import annotations

import re

STATUSES = ("active", "open", "checked", "blocked", "done")
GOALS_MAX = 12  # done goals are dropped first when the list is full
SINCE_SHOWN = 3  # progress lines shown under a checked/blocked goal
SINCE_CHARS = 120  # ... each cut to this (a battle line lists every move used)
DONE_SHOWN = 3  # planner view: the newest done goals, without their notes (RUN009: 5 done goals, 600 characters)
LINE = re.compile(r"^\s*[-*]?\s*(?:\[?\d+\]?[.):]?\s*)?\[?(active|open|done|checked|blocked|dropped)\]?\s*[:\-]?\s*(.+)$",
                  re.IGNORECASE)
NOTE = re.compile(r"\s+(?:\||—|--)\s+")  # "<goal> | <note or reason> | tried: a; b"
TRIED = re.compile(r"^\s*tried\s*:\s*", re.IGNORECASE)
TRIED_MAX = 8  # approaches remembered per goal
TRIED_SHOWN = 4  # the newest ones shown to the planner (it copied whole lists into every reply: D-068, D-070)
NOTHING = ("none", "nothing", "nothing yet", "none yet", "(none yet)", "(none)", "-", "n/a")  # "tried: none" is not an approach
TAGS = re.compile(r"\[[^\]]*\]?|[\[\]]|\(and \d+ earlier\)|kept by code, do not copy:?", re.IGNORECASE)  # code's
STATUS = re.compile(r"\b(?:changed since|progress since|maps entered since|(?:checked|blocked|active|open) "
                    r"(?:at|since) #\d+)\b.*$", re.IGNORECASE)  # code's status line copied without its brackets
LABEL = re.compile(r"^\s*(?:(?:note|tried)\s*:\s*)+", re.IGNORECASE)  # "note: note: ..." copied from the view
CODE_PHRASES = ("nothing has changed since", "worth trying again", "no progress since")
WORDS_MAX = 12  # per tried approach
STUCK_AFTER = 30  # decisions an active goal may go without progress before the planner is asked to review it
STUCK_PARK = 3  # reviews of one active goal after which code marks it blocked and moves to the next open goal
PARK_HOLD = 150  # decisions after parking from which any progress brings a parked goal back (before: only related)
COMMON = frozenset("the and with from into then that this there their find get got reach reached go talk talked "
                   "explore visit obtain return back pokemon pokémon your for more some next new first way out try "
                   "use used near".split())  # words that relate any goal to any progress line


def clean(text: str) -> str:
    """The agent's own words without what it copied from code's view: [bracketed] status tags, "(and N earlier)",
    "kept by code", repeated "note:" labels, and code's phrases ("nothing has changed since")."""
    text = " ".join(STATUS.sub("", LABEL.sub("", TAGS.sub(" ", text or ""))).split()).strip(" ;,.:|-")
    return "" if any(p.startswith(text.lower()) for p in CODE_PHRASES) else text  # a code phrase, or part of one


def approach(text: str) -> str:
    """One tried approach, at most WORDS_MAX words, cut before an unclosed "(" so no half phrase is kept."""
    short = " ".join(clean(text).split()[:WORDS_MAX])
    if short.count("(") > short.count(")"):  # cut off inside a bracket (now, or when it was saved)
        short = short[:short.rindex("(")].strip()
    return "" if short.lower() in NOTHING else short.strip(" ;,.:")


def parse(block: str) -> list[tuple[str, str, str, list[str]]]:
    """GOALS lines -> (status, text, note, tried), in the agent's order (a leading "1." is ignored). A part starting
    "tried:" lists approaches already tried, separated by ";". Lines in another shape are ignored. Code's own text
    copied back from the goal view is removed first (`clean`)."""
    out = []
    for line in (block or "").splitlines():
        m = LINE.match(TAGS.sub(" ", line))  # before splitting: a copied "[checked at #4; ...]" holds a ";"
        if m:
            text, *rest = NOTE.split(m.group(2).strip())
            tried = [a for part in rest if TRIED.match(part) for t in TRIED.sub("", part).split(";")
                     if (a := approach(t))]
            note = clean(" | ".join(part for part in rest if not TRIED.match(part)))
            out.append((m.group(1).lower(), " ".join(clean(text).split()[:20]), note, tried))
    return out


def tidy(state) -> None:
    """Clean goals saved before `clean` existed (checkpoints from RUN006 and earlier): notes and tried approaches
    without code's copied text, duplicates and half phrases."""
    for g in state.goals:
        g["text"] = clean(g["text"]) or g["text"]
        g["note"] = clean(g.get("note", ""))
        tried = []
        for t in g.get("tried", []):
            if (a := approach(t)) and all(not _same(a, old) for old in tried):
                tried.append(a)
        g["tried"] = tried[-TRIED_MAX:]


def _same(a: str, b: str) -> bool:
    words = lambda s: " ".join(re.sub(r"[^\w']+", " ", s.lower()).split())
    return words(a) == words(b) or words(a).startswith(words(b)) or words(b).startswith(words(a))


def apply(state, block: str, n: int, cut_off: bool = False) -> None:
    """Merge the planner's GOALS section into `state.goals`: update statuses (recording when and at which progress
    level), add new goals, drop dropped ones, and keep the agent's order. A reply `cut_off` at max_tokens is only
    part of the list: its last line may be half a goal, and goals it did not reach are kept, not dropped."""
    lines = parse(block)
    if cut_off:
        lines = lines[:-1]
    if not lines:
        return
    order = []
    for status, text, note, tried in lines:
        g = next((g for g in state.goals if g not in order and _same(g["text"], text)), None)
        if g is not None and g.get("parked") and g["status"] == "blocked" and status in ("active", "open") \
                and not worth_retrying(state, g):
            status = "blocked"  # parked by code (STUCK_PARK reviews): it stays blocked until something new happens
        if status == "dropped":
            if g is not None:
                state.goals.remove(g)
            continue
        if g is None:
            g = {"id": max((x["id"] for x in state.goals), default=0) + 1, "text": text, "status": "open",
                 "at": n, "since": n, "level": state.progress, "note": "", "tried": []}
            state.goals.append(g)
        if status != g["status"]:
            g.update(status=status, since=n, level=state.progress, heard=_talks(state), reviews=0)
        if note:
            g["note"] = " ".join(note.split()[:20])
        for t in tried:  # cumulative: what was tried stays tried (already cut to WORDS_MAX by `approach`)
            if all(not _same(t, old) for old in g.setdefault("tried", [])):
                g["tried"].append(t)
        del g["tried"][:-TRIED_MAX]
        order.append(g)
    kept = [g for g in state.goals if g not in order
            and (cut_off or g["status"] in ("checked", "blocked"))]  # keep their history
    state.goals[:] = order + kept
    active = [g for g in state.goals if g["status"] == "active"]
    for g in active[1:]:  # one at a time: the first one named
        g["status"] = "open"
    done = [g for g in state.goals if g["status"] == "done"]
    while len(state.goals) > GOALS_MAX and done:
        state.goals.remove(done.pop(0))
    advance(state, n)


def advance(state, n: int) -> None:
    """No active goal: the next open one in the agent's order becomes active."""
    if not any(g["status"] == "active" for g in state.goals):
        nxt = next((g for g in state.goals if g["status"] == "open"), None)
        if nxt is not None:
            nxt.update(status="active", since=n, level=state.progress, heard=_talks(state))


def stuck(state, n: int) -> str | None:
    """The active goal has gone STUCK_AFTER decisions without code-counted progress (asked once per stretch)."""
    g = next((g for g in state.goals if g["status"] == "active"), None)
    if g is None:
        return None
    if state.progress > g.get("mark", g["level"]) or _talks(state) > g.get("heard", _talks(state)):
        # progress or new conversations (a cutscene): the clock starts again (RUN008: one new map early on kept a
        # goal from ever being reviewed again, for 170 decisions)
        g.update(mark=state.progress, heard=_talks(state), reviewed=n)
        return None
    last = max(g["since"], g.get("reviewed", 0))
    if n - last < STUCK_AFTER:
        return None
    g["reviewed"] = n
    g["reviews"] = g.get("reviews", 0) + 1
    places = ", ".join(f"map {mid} x{k}" for mid, k in _entered(state, last).most_common(4)) or "none"
    if g["reviews"] >= STUCK_PARK:
        # RUN010: the free planner kept "Obtain Pokédex and Poké Balls" active through 10 reviews (~1,000 decisions)
        # while its open goal "Begin journey ... toward Viridian City" waited
        g.update(status="blocked", since=n, level=state.progress, parked=n, reviews=0)
        advance(state, n)
        nxt = next((x for x in state.goals if x["status"] == "active"), None)
        return (f'your active goal "{g["text"]}" went {STUCK_PARK} reviews without progress, so code marked it '
                "blocked (it is worth trying again once something new happens); "
                + (f'your next open goal "{nxt["text"]}" is now active: plan for it' if nxt
                   else "write a different goal to pursue meanwhile"))
    return (f'your active goal "{g["text"]}" has had no progress for {n - last} decisions (maps entered '
            f"meanwhile: {places}): note what you tried, then mark it checked or blocked, or change your approach")


LEFT_AFTER = 30  # decisions away from a place the active goal names before the goal view says so


def _left(state, text: str) -> str:
    """The active goal names a place (a Town Map name) the agent was in and left LEFT_AFTER+ decisions ago:
    "you left VIRIDIAN CITY at #569, now in VIRIDIAN FOREST; " (RUN009: "Explore VIRIDIAN CITY: find the Gym" stayed
    active ~1,000 decisions in the forest through four stuck reviews)."""
    if not state.visits:
        return ""
    base = lambda mid: state.places.get(mid, "").split(" (")[0]
    here = base(state.visits[-1][0])
    for name in {base(mid) for mid, _ in state.visits if base(mid)}:
        if name == here or name not in text.upper():
            continue
        after = [at for (mid, _), (_, at) in zip(state.visits, state.visits[1:]) if base(mid) == name]
        if after and state.decisions - after[-1] >= LEFT_AFTER and not any(n in text.upper() for n in (here,) if n):
            return f"you left {name} at #{after[-1]}, now in {here or 'another place'}; "
    return ""


def _talks(state) -> int:
    from pokemon_agent.state import conversations
    return conversations(state)


def _entered(state, since: int):
    from pokemon_agent.journey import entered_since
    return entered_since(state, since)


def needs_goals(state) -> bool:
    """Nothing to pursue: no goal yet, or every goal done, checked or blocked."""
    return not any(g["status"] in ("active", "open") for g in state.goals)


def changed_since(state, g: dict) -> list[str]:
    """Code-written progress after the goal was checked or blocked (story lines and evidence, newest last)."""
    if state.progress <= g["level"]:
        return []
    lines = [s for s in state.story if _decision(s) > g["since"]]
    lines += [f"#{e['at']} {e['text']}" for e in state.evidence if e["at"] > g["since"]]
    return sorted(set(lines), key=_decision)[-SINCE_SHOWN:] or ["something new happened"]


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-zé']{3,}", text.lower()) if w not in COMMON}


def worth_retrying(state, g: dict) -> list[str]:
    """`changed_since`; but a goal parked by code (STUCK_PARK) comes back only on progress lines sharing a word with
    it, or on any progress once PARK_HOLD decisions have passed since parking. TEST-P1: reaching VIRIDIAN CITY
    brought back the parked "get the Pokédex from Oak", and the agent walked back to Pallet with nothing new for Oak;
    "received OAK's PARCEL" would have been related."""
    lines = changed_since(state, g)
    if not g.get("parked") or not lines or state.decisions - g["parked"] >= PARK_HOLD:
        return lines
    words = _words(g["text"])
    return [line for line in lines if words & _words(line)]


def _decision(line: str) -> int:
    m = re.match(r"#(\d+)", line)
    return int(m.group(1)) if m else 0


def describe(state, full: bool = True) -> str:
    """Planner view (`full`): every goal with its status and history, or a note that there are none yet. Picker
    view: the active goal, plus what is checked or blocked (so it does not walk back into it)."""
    if not state.goals:
        return "Your goals: none yet. Write your own in GOALS." if full else ""
    rows, done = [], sorted((g for g in state.goals if g["status"] == "done"), key=lambda g: -g["since"])
    for g in sorted(state.goals, key=lambda g: STATUSES.index(g["status"])):  # stable: the agent's order within
        if not full and g["status"] in ("open", "done"):
            continue
        row = f"- {g['status']}: {g['text']}"
        if g["status"] == "done":  # finished: its notes and tried approaches no longer help
            if g in done[:DONE_SHOWN]:
                rows.append(row)
            continue
        tried = g.get("tried", [])
        earlier = f" (and {len(tried) - TRIED_SHOWN} earlier)" if len(tried) > TRIED_SHOWN else ""
        kept = ([f"note: {g['note']}"] if g["note"] else []) + (["tried: " + "; ".join(tried[-TRIED_SHOWN:]) + earlier]
                                                                 if tried else [])
        if g["status"] in ("checked", "blocked"):
            since = [line[:SINCE_CHARS] for line in worth_retrying(state, g)]
            row += (f" [{g['status']} at #{g['since']}; changed since: {'; '.join(since)}: worth trying again]"
                    if since else f" [{g['status']} at #{g['since']}; nothing has changed since]")
        elif full and g["status"] == "active":
            places = ", ".join(f"map {mid} x{k}" for mid, k in _entered(state, g["since"]).most_common(4))
            row += (f" [active since #{g['since']}; " + (f"maps entered since: {places}; " if places else "")
                    + _left(state, g["text"])
                    + ("progress since: " + "; ".join(line[:SINCE_CHARS] for line in changed_since(state, g))
                       if state.progress > g["level"]
                       else "no progress since") + "]")
        elif full and g["status"] == "open":
            row += f" [open since #{g['since']}]"
        if kept:  # on its own line, so the planner copies the goal line without its history
            row += "\n    kept by code, do not copy: " + " | ".join(kept) if full else " | " + " | ".join(kept)
        rows.append(row)
    if full and len(done) > DONE_SHOWN:
        rows.append(f"(and {len(done) - DONE_SHOWN} more done goals)")
    head = "Your goals (your own list, kept by code between plans):" if full else "Your goals:"
    return head + "\n" + "\n".join(rows) if rows else ""
