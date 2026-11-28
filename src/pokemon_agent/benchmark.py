"""Official run statistics (RUN001, ...): milestones checked by code, each with a snapshot of the run's numbers.

Every decision, `check` looks for milestones that code can prove from allowed reads and its own records, with no
model call: the party (starter, a party of 6, levels 20/30/40/50), the bag (OAK's PARCEL received, then delivered),
battle records (first wild win, first trainer win, first catch), texts the game showed (Pokédex, the eight badges,
Hall of Fame) and first arrival in each town or city. The first time one is reached, the run's cumulative numbers
are recorded with it (`snapshot`), so runs and models can be compared milestone by milestone. `write` saves
`benchmark.json` and `benchmark.md` in the run folder. Model-claimed milestones (milestones.py) are kept apart.
"""

from __future__ import annotations

import json
import re

TOWNS = ("VIRIDIAN CITY", "PEWTER CITY", "CERULEAN CITY", "VERMILION CITY", "LAVENDER TOWN", "CELADON CITY",
         "FUCHSIA CITY", "SAFFRON CITY", "CINNABAR ISLAND", "INDIGO PLATEAU")
BADGES = ("BOULDERBADGE", "CASCADEBADGE", "THUNDERBADGE", "RAINBOWBADGE", "SOULBADGE", "MARSHBADGE",
          "VOLCANOBADGE", "EARTHBADGE")
LEVELS = (20, 30, 40, 50)
PARCEL = "OAK's PARCEL"


def _said(state, pattern: str) -> bool:
    """A text the game showed (any conversation, sign or battle page, pages joined) matches `pattern`."""
    rx = re.compile(pattern, re.IGNORECASE)
    return any(rx.search(t.replace(" / ", " ")) for t in list(state.heard) + list(state.talk))


def _battle(state, kind: str, result: str) -> bool:
    return any(f"{kind} battle" in b and f": {result}" in b for b in state.battles)


def checks(state, obs) -> list[tuple[str, str]]:
    """(id, title) of every milestone code can see as reached right now."""
    party = tuple(m for m in obs.party if m.level > 0)  # a new Pokémon's data is written a moment after the count
    bag = {name for name, _ in obs.bag}
    out = []
    if party:
        out.append(("starter", "Got a starter Pokémon"))
    if _battle(state, "wild", "won"):
        out.append(("first_wild_win", "Won a wild battle"))
    if _battle(state, "trainer", "won"):
        out.append(("first_trainer_win", "Won a trainer battle"))
    if _battle(state, "wild", "caught it"):
        out.append(("first_catch", "Caught a Pokémon"))
    if len(party) >= 6:
        out.append(("party_6", "Six Pokémon in the party"))
    top = max((m.level for m in party), default=0)
    out += [(f"level_{k}", f"A Pokémon reached level {k}") for k in LEVELS if top >= k]
    if PARCEL in bag:
        out.append(("parcel_received", "Received OAK's PARCEL"))
    if PARCEL not in bag and "parcel_received" in state.benchmark:
        out.append(("parcel_delivered", "Delivered OAK's PARCEL"))
    if _said(state, r"\b(got|received)\b\W+POK.DEX"):
        out.append(("pokedex", "Received the POKéDEX"))
    out += [(f"badge_{b.lower()}", f"Received the {b}") for b in BADGES  # Misty: "You can have the CASCADEBADGE"
            if _said(state, rf"\b(received|have|take|earned|here's)\W+(the\W+|this\W+)?{b}")]
    out += [(f"town_{t.lower().replace(' ', '_')}", f"Reached {t}") for t in TOWNS
            if any(s.endswith(f"reached {t}") for s in state.story) or state.places.get(obs.nav.map_id, "")
            .startswith(t)]
    if _said(state, r"HALL OF FAME"):
        out.append(("hall_of_fame", "Entered the HALL OF FAME"))
    return out


def snapshot(state, obs, n: int, counters: dict) -> dict:
    """The run's cumulative numbers at decision `n` (counters include earlier sessions of the same run)."""
    c = counters
    frames = c.get("frames", 0)
    return {"decision": n,
            "game_time_min": round(frames / 60 / 60, 1),
            "wall_time_min": round(c.get("wall_ms", 0) / 60000, 1),
            "model_calls": c.get("model_calls", 0),
            "calls_by_role": {k[len("calls_"):]: v for k, v in sorted(c.items()) if k.startswith("calls_")},
            "prompt_tokens": c.get("prompt_tokens", 0), "completion_tokens": c.get("completion_tokens", 0),
            "cost_usd": round(c.get("cost_usd", 0.0), 4),
            "fallback_answers": c.get("fallback_answers", 0), "invalid_replies": c.get("invalid_replies", 0),
            "model_errors": c.get("model_errors", 0),
            "actions": c.get("actions_attempted", 0), "steps": c.get("steps_confirmed", 0),
            "maps_known": len(state.memory.maps),
            "battles": dict(state.battle_counts),
            "party": [f"{m.name} L{m.level}" for m in obs.party],
            "money": obs.money}


def check(state, obs, n: int, counters: dict) -> list[dict]:
    """Records for milestones reached for the first time (also stored in `state.benchmark`)."""
    new = []
    for mid, title in checks(state, obs):
        if mid not in state.benchmark:
            rec = {"source": "code", "id": mid, "title": title, "status": "confirmed", "decision": n,
                   "verified_by": "code check (allowed reads and code-written records)",
                   "stats": snapshot(state, obs, n, counters)}
            state.benchmark[mid] = rec
            new.append(rec)
    return new


def write(run_dir, manifest: dict, state, counters: dict, end: dict | None = None) -> None:
    """benchmark.json (everything) and benchmark.md (one table) for this session of the run; `end` is the
    `snapshot` at the end of the session (party, battles, maps known: evaluation.py reports them)."""
    records = sorted(state.benchmark.values(), key=lambda r: r["decision"])
    data = {"run_name": state.run_name or manifest.get("run_id"), "session": manifest.get("run_id"),
            "code_commit": manifest.get("code_commit"), "models": manifest.get("models"),
            "vision": manifest.get("vision"), "config_overrides": manifest.get("config_overrides"),
            "milestones": records, "totals": {k: v for k, v in counters.items()}, "end": end}
    (run_dir / "benchmark.json").write_text(json.dumps(data, indent=2, default=str))
    rows = ["| Milestone | Decision | Game time (min) | Model calls | Tokens in / out | Cost (USD) | Party |",
            "|---|---|---|---|---|---|---|"]
    for r in records:
        s = r["stats"]
        rows.append(f"| {r['title']} | {r['decision']} | {s['game_time_min']} | {s['model_calls']} "
                    f"| {s['prompt_tokens']:,} / {s['completion_tokens']:,} | {s['cost_usd']:.4f} "
                    f"| {', '.join(s['party'])} |")
    head = (f"# {data['run_name']} (session {data['session']})\n\nModels: "
            + ", ".join(f"{role}: {m}" for role, m in (data["models"] or {}).items())
            + f"\n\nCode: {data['code_commit']}\n\n")
    (run_dir / "benchmark.md").write_text(head + "\n".join(rows) + "\n")
