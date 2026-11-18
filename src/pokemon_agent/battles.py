"""Battle record (M07): what happened in one battle, read from the battle text the player saw.

Code-written, so the planner can learn from it without trusting its own memory: who was fought, which moves were
used, what the game said about them (super effective, missed...) and how it ended. Reads no RAM beyond the party.
"""

from __future__ import annotations

import re
from collections import Counter

BATTLES_KEPT = 10
TEXTS_KEPT = 60  # pages kept per battle

# Phrases the game prints (pokered battle text), lower case, checked in this order
OUTCOMES = (("was caught", "caught it"), ("blacked out", "lost (whole party fainted)"),
            ("out of useable", "lost (whole party fainted)"), ("got away safely", "ran away"),
            (" defeated ", "won"), ("for winning", "won"), ("exp. points", "won"))
EFFECTS = ("super effective", "not very effective", "doesn't affect", "critical hit", "missed", "can't escape",
           "broke free", "appeared to be caught", "so close")
ENEMY = re.compile(r"(?:Wild|sent out|Enemy)\s+([A-Z][A-Z0-9'.é♂♀ -]*?[A-Z0-9'.é♂♀])\s*(?:appeared|!|fainted)")
TRAINER = re.compile(r"([A-Z][A-Za-z0-9.' é♂♀]*?)\s+wants\s+to\s+fight")


def start(kind: str, n: int) -> dict:
    return {"kind": kind, "from": n, "moves": {}, "texts": []}


def note(record: dict, option, pages, move_names) -> None:
    """After one action in battle: the move or command chosen, and the pages it showed."""
    if option.kind == "fight" or option.kind == "select" and (option.arg in move_names
                                                               or option.arg in ("RUN", "ITEM", "PKMN")):
        record["moves"][option.arg] = record["moves"].get(option.arg, 0) + 1
    elif option.kind == "switch":
        record["moves"][f"switched to {option.arg}"] = record["moves"].get(f"switched to {option.arg}", 0) + 1
    elif option.kind == "catch":
        record["moves"][f"threw {option.arg}"] = record["moves"].get(f"threw {option.arg}", 0) + 1
    record["texts"] = (record["texts"] + [p.replace(" / ", " ") for p in pages])[-TEXTS_KEPT:]


def outcome(record: dict, party=()) -> str:
    """How the battle ended, from its text; with no result text, a party with no HP left lost it (the first rival
    battle can be lost without "blacked out")."""
    text = " ".join(record["texts"]).lower()
    found = next((what for phrase, what in OUTCOMES if phrase in text), None)
    if found is None and party and all(m.hp == 0 for m in party):
        return "lost (whole party fainted)"
    return found or "ended (no result text seen)"


def summary(record: dict, n: int, party) -> str:
    """One line: `#from-n wild battle vs PIDGEY: won; moves used: TACKLE x3; game said: missed x1; party after: ...`."""
    text = " ".join(record["texts"])
    foes = list(dict.fromkeys(ENEMY.findall(text)))
    trainer = TRAINER.search(text)
    who = (f"{trainer.group(1)} (" + ", ".join(foes) + ")" if trainer else ", ".join(foes)) or "unknown"
    moves = ", ".join(f"{m} x{k}" for m, k in record["moves"].items()) or "none"
    said = Counter(e for e in EFFECTS for t in record["texts"] if e in t.lower())
    hp = ", ".join(f"{m.name} {m.hp}/{m.max_hp}" for m in party)
    return (f"#{record['from']}-{n} {record['kind']} battle vs {who}: {outcome(record, party)}; moves used: {moves}"
            + (f"; game said: {', '.join(f'{e} x{k}' for e, k in said.items())}" if said else "")
            + (f"; party after: {hp}" if hp else ""))
