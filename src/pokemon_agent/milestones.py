"""Milestone claims: the model proposes, code-written evidence confirms, a checkpoint is saved.

Evidence: the party count grew (an allowed read), or `state.evidence` has an entry the code wrote within
LATE_VERIFY_WINDOW decisions (a battle won, an item gained or lost from the bag, a "received ...!" text).
"""

from __future__ import annotations

import re

from pokemon_agent.environment import Observation
from pokemon_agent.rom_profile import read_party_count
from pokemon_agent.runlog import RunLog
from pokemon_agent.runner import Runner
from pokemon_agent.state import AgentState, add_story

LATE_VERIFY_WINDOW = 10  # decisions between a claim and the evidence for it (either order)


# What a claim is about (its words) -> what evidence can back it (words in the evidence text)
KINDS = ((("beat", "defeat", "won", "win ", "victory"), ("battle won",)),
         (("caught", "catch", "captur"), ("caught it",)),
         (("got", "receiv", "obtain", "deliver", "gave", "given", "item", "parcel", "badge", "bought", "buy"),
          ("bag ", "read ")))


GENERIC = {"received", "receive", "obtained", "starter", "pokémon", "pokemon", "from", "with", "item", "first",
           "chose", "choose", "professor", "prof", "after", "battle", "rival", "lab"}  # words that name nothing


def _fresh(state: AgentState, n: int, claim: str = "") -> list[dict]:
    """Evidence not yet used by a confirmed milestone, from the last LATE_VERIFY_WINDOW decisions, of a kind that
    fits the claim ("beat my rival" needs a battle won; "got the parcel" a bag change or a "received" text). A claim
    in none of these words may rest on any fresh evidence."""
    fresh = [e for e in state.evidence[state.evidence_used:] if n - e["at"] <= LATE_VERIFY_WINDOW]
    words = f" {claim.lower()} "
    kinds = [ev for said, ev in KINDS if any(w in words for w in said)]
    if not kinds:
        return fresh
    fits = [e for e in fresh if any(k in e["text"] for ev in kinds for k in ev)]
    named = {w.lower() for w in re.findall(r"[A-Za-zé']{4,}", claim) if w.lower() not in GENERIC}
    # text evidence must name what the claim is about ("Received Charmander" is not backed by "RED received a
    # SQUIRTLE!"); a bag change or a battle result stands on its own
    return [e for e in fits if not e["text"].startswith("read ") or any(w in e["text"].lower() for w in named)]


def note_milestone(runner: Runner, log: RunLog, state: AgentState, obs: Observation, text: str, n: int,
                   on_checkpoint=None) -> dict | None:
    """Record a model-proposed milestone. `confirmed` only when an allowed read substantiates
    it (party grew since the last confirmed milestone), otherwise `pending_review`. A repeat of
    an earlier claim's wording is a duplicate unless it can now be confirmed. Called between actions, so `on_checkpoint(tag)` may save a checkpoint."""
    log.count("milestone_candidates")
    norm = " ".join(text.lower().split())
    party = read_party_count(runner)
    grew = party is not None and state.party_verified is not None and party > state.party_verified
    fresh = _fresh(state, n, text)
    if not (grew or fresh) and any(m["norm"] == norm for m in state.milestones):
        log.count("milestone_duplicates")  # same claim, nothing new to verify
        return None
    status, verified_by = "pending_review", None
    if grew:
        status, verified_by = "confirmed", f"party count {state.party_verified} -> {party}"
        state.party_verified = party
    elif fresh:
        status, verified_by = "confirmed", "; ".join(f"#{e['at']} {e['text']}" for e in fresh)
        state.evidence_used = len(state.evidence)
    screen_text = [ln.text.strip() for ln in obs.screen.dialogue.lines] if obs.screen and obs.screen.dialogue else []
    rec = {"decision": n, "text": text, "norm": norm, "status": status, "verified_by": verified_by,
           "evidence": {"observation_ref": list(obs.ref), "mode": obs.mode, "map_id": obs.nav.map_id,
                        "x": obs.nav.x, "y": obs.nav.y, "screen_text": screen_text,
                        "recent_actions": state.history[-3:]}}
    state.milestones.append(rec)
    state.events.append(f"#{n} claimed milestone \"{text}\": {status}")
    log.count("milestones_confirmed" if status == "confirmed" else "milestones_pending")
    if status == "confirmed":
        add_story(state, f"#{n} milestone: {text}")
    if on_checkpoint is not None:
        try:
            rec = rec | {"checkpoint": str(on_checkpoint(f"m{len(state.milestones):02d}"))}
        except OSError as e:  # never claim a checkpoint that was not written
            rec = rec | {"checkpoint": None, "checkpoint_error": str(e)}
    log.milestone(rec)
    return rec




def verify_pending(runner: Runner, log: RunLog, state: AgentState, n: int, on_checkpoint=None) -> dict | None:
    """New evidence (party grew, or code-written evidence): confirm the most recent pending claim if it is recent
    (the agent often claims at the YES prompt, a few decisions before the game adds the Pokémon). At a boundary."""
    party = read_party_count(runner)
    pending = [m for m in state.milestones if m["status"] == "pending_review" and n - m["decision"] <= LATE_VERIFY_WINDOW]
    grew = party is not None and state.party_verified is not None and party > state.party_verified
    if not pending:
        return None
    claim = pending[-1]
    fresh = _fresh(state, n, claim["text"])
    if not (grew or fresh):
        return None
    if grew:
        why = f"party count {state.party_verified} -> {party}"
        state.party_verified = party
    else:
        why = "; ".join(f"#{e['at']} {e['text']}" for e in fresh)
        state.evidence_used = len(state.evidence)
    if any(m["status"] == "confirmed" and m["norm"] == claim["norm"] for m in state.milestones):
        return None  # already confirmed with other evidence
    rec = {"decision": n, "text": claim["text"], "norm": claim["norm"], "status": "confirmed",
           "verified_by": f"{why}, {n - claim['decision']} decisions after the claim",
           "claimed_at": claim["decision"], "evidence": claim["evidence"]}
    state.milestones.append(rec)
    state.events.append(f"#{n} milestone \"{claim['text']}\" confirmed (party grew)")
    add_story(state, f"#{n} milestone: {claim['text']}")
    log.count("milestones_confirmed")
    if on_checkpoint is not None:
        try:
            rec = rec | {"checkpoint": str(on_checkpoint(f"m{len(state.milestones):02d}"))}
        except OSError as e:
            rec = rec | {"checkpoint": None, "checkpoint_error": str(e)}
    log.milestone(rec)
    return rec
