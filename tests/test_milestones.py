import json

from fakes import FakeEmulator
from pokemon_agent.milestones import note_milestone
from pokemon_agent.options import parse_milestone
from pokemon_agent.state import AgentState
from pokemon_agent.environment import Observation
from pokemon_agent.rom_profile import KNOWN_ROMS, PARTY_COUNT, Nav
from pokemon_agent.runlog import RunLog
from pokemon_agent.runner import Runner
from pokemon_agent.screen import decode

OBS = Observation((1, 7), 0, "overworld", Nav("current", 40, 5, 3, "up", "none"), decode(bytes([0x7F] * 360)))


def _setup(tmp_path, party=0):
    emu = FakeEmulator()
    emu.memory[PARTY_COUNT] = party
    r = Runner(emu, rom_sha1=next(iter(KNOWN_ROMS)))
    return emu, r, RunLog(tmp_path, {}, run_id="m"), AgentState(party_verified=party)


def test_parse_milestone():
    assert parse_milestone("I got it.\nANSWER: 2\nMILESTONE: received Charmander") == "received Charmander"
    assert parse_milestone("ANSWER: 2") is None and parse_milestone("MILESTONE:   ") is None


def test_unverified_claim_is_pending_then_confirmed_when_party_grows(tmp_path):
    emu, r, log, st = _setup(tmp_path)
    made = []
    rec = note_milestone(r, log, st, OBS, "got a starter", 3, on_checkpoint=lambda tag: made.append(tag) or tag)
    assert rec["status"] == "pending_review" and rec["checkpoint"] == "m01"
    assert note_milestone(r, log, st, OBS, "Got a  STARTER", 4) is None  # duplicate wording, nothing new
    emu.memory[PARTY_COUNT] = 1
    rec = note_milestone(r, log, st, OBS, "got a starter", 5, on_checkpoint=lambda tag: tag)
    assert rec["status"] == "confirmed" and rec["verified_by"] == "party count 0 -> 1"
    assert note_milestone(r, log, st, OBS, "got a starter", 6) is None  # confirmed once only
    rec = note_milestone(r, log, st, OBS, "picked a pokemon", 7)
    assert rec["status"] == "pending_review"  # party has not grown again
    lines = [json.loads(x) for x in (log.dir / "milestones.jsonl").read_text().splitlines()]
    assert [x["status"] for x in lines] == ["pending_review", "confirmed", "pending_review"]
    assert lines[0]["evidence"]["observation_ref"] == [1, 7] and lines[0]["evidence"]["map_id"] == 40
    c = log.counters
    assert (c["milestone_candidates"], c["milestone_duplicates"], c["milestones_confirmed"]) == (5, 2, 1)


def test_failed_checkpoint_is_not_claimed(tmp_path):
    _, r, log, st = _setup(tmp_path)

    def full(tag):
        raise OSError(28, "No space left on device")

    rec = note_milestone(r, log, st, OBS, "x", 1, on_checkpoint=full)
    assert rec["checkpoint"] is None and "No space" in rec["checkpoint_error"]


def test_agent_state_round_trips_milestones(tmp_path):
    emu, r, log, st = _setup(tmp_path)
    emu.memory[PARTY_COUNT] = 1
    note_milestone(r, log, st, OBS, "starter", 1)
    back = AgentState.from_dict(json.loads(json.dumps(st.to_dict())))
    assert back.party_verified == 1 and back.milestones[0]["status"] == "confirmed"


def test_pending_claim_confirmed_when_party_grows_soon_after(tmp_path):
    from pokemon_agent.milestones import verify_pending
    emu, r, log, st = _setup(tmp_path)
    rec = note_milestone(r, log, st, OBS, "chose charmander", 92)
    assert rec["status"] == "pending_review"
    assert verify_pending(r, log, st, 95) is None  # party has not grown yet
    emu.memory[PARTY_COUNT] = 1
    rec = verify_pending(r, log, st, 95, on_checkpoint=lambda tag: tag)
    assert rec["status"] == "confirmed" and rec["claimed_at"] == 92 and rec["checkpoint"] == "m02"
    assert "3 decisions after the claim" in rec["verified_by"] and st.party_verified == 1
    assert verify_pending(r, log, st, 96) is None  # once only


def test_old_pending_claim_is_not_confirmed(tmp_path):
    from pokemon_agent.milestones import verify_pending
    emu, r, log, st = _setup(tmp_path)
    note_milestone(r, log, st, OBS, "something", 10)
    emu.memory[PARTY_COUNT] = 1
    assert verify_pending(r, log, st, 40) is None


def test_milestone_none_answers_are_not_claims():
    for text in ("MILESTONE: none yet", "MILESTONE: None", "MILESTONE: n/a", "MILESTONE: no"):
        assert parse_milestone(text) is None
    assert parse_milestone("MILESTONE: Got CHARMANDER") == "Got CHARMANDER"
    assert parse_milestone("MILESTONE: Northern exit found") == "Northern exit found"


def test_code_written_evidence_confirms_a_claim_in_either_order(tmp_path):
    from pokemon_agent.milestones import verify_pending
    from pokemon_agent.state import add_evidence
    emu, r, log, st = _setup(tmp_path, party=1)
    add_evidence(st, 40, "trainer battle won")
    rec = note_milestone(r, log, st, OBS, "beat my rival", 42)
    assert rec["status"] == "confirmed" and rec["verified_by"] == "#40 trainer battle won"
    assert note_milestone(r, log, st, OBS, "won a battle", 43)["status"] == "pending_review"  # evidence used once
    rec = note_milestone(r, log, st, OBS, "delivered the parcel", 60)
    assert rec["status"] == "pending_review" and verify_pending(r, log, st, 61) is None
    add_evidence(st, 63, "bag no longer has OAK's PARCEL")
    rec = verify_pending(r, log, st, 63)
    assert rec["status"] == "confirmed" and rec["claimed_at"] == 60
    assert rec["verified_by"] == "#63 bag no longer has OAK's PARCEL, 3 decisions after the claim"
    add_evidence(st, 90, 'read "BLUE received / OAK\'s PARCEL!"')
    assert note_milestone(r, log, st, OBS, "got the parcel", 120)["status"] == "pending_review"  # too old


def test_bag_changes_and_received_texts_become_evidence():
    from pokemon_agent.options import Option, Outcome
    from pokemon_agent.state import note_changes, note_result
    st, pending = AgentState(), {}
    nav = Nav("current", 42, 3, 4, "up", "none")
    note_changes(st, Observation((0, 0), 0, "overworld", nav, None), 1, 1, 1, pending)
    note_result(st, Option("advance"), Outcome("completed", "page_advanced", 1, (), pages=(
        "BLUE got / OAK's PARCEL!",)), OBS, 2)
    parcel = Observation((0, 0), 0, "overworld", nav, None, bag=(("OAK's PARCEL", 1),))
    note_changes(st, parcel, 3, 1, 1, pending)
    note_changes(st, Observation((0, 0), 0, "overworld", nav, None), 9, 1, 1, pending)
    assert [e["text"] for e in st.evidence] == ['read "BLUE got / OAK\'s PARCEL!"', "bag gained OAK's PARCEL",
                                                "bag no longer has OAK's PARCEL"]
    assert AgentState.from_dict(st.to_dict()).evidence == st.evidence


def test_a_claim_needs_evidence_of_its_kind(tmp_path):
    from pokemon_agent.state import add_evidence
    emu, r, log, st = _setup(tmp_path, party=1)
    add_evidence(st, 40, "bag gained POTION")
    assert note_milestone(r, log, st, OBS, "Defeated the rival", 41)["status"] == "pending_review"  # a bag change
    assert note_milestone(r, log, st, OBS, "Received a POTION", 42)["status"] == "confirmed"
    add_evidence(st, 50, "wild battle won")
    assert note_milestone(r, log, st, OBS, "Got OAK's PARCEL", 51)["status"] == "pending_review"  # a battle win
    assert note_milestone(r, log, st, OBS, "Won my first battle", 52)["status"] == "confirmed"


def test_text_evidence_must_name_what_the_claim_is_about(tmp_path):
    """Run 20261115-223426: "Received Charmander as starter Pokémon" was confirmed by "RED received a SQUIRTLE!"."""
    from pokemon_agent.state import add_evidence
    emu, r, log, st = _setup(tmp_path, party=1)
    for n in (73, 74, 75):
        add_evidence(st, n, 'read "RED received / a SQUIRTLE!"')
    assert len(st.evidence) == 1  # the same page over three actions is one piece of evidence
    assert note_milestone(r, log, st, OBS, "Received Charmander as starter Pokémon", 76)["status"] == "pending_review"
    add_evidence(st, 80, 'read "BLUE got / OAK\'s PARCEL!"')
    assert note_milestone(r, log, st, OBS, "Got OAK's PARCEL from the clerk", 81)["status"] == "confirmed"
