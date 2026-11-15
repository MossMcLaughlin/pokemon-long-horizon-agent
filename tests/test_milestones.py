import json

from fakes import FakeEmulator
from pokemon_agent.agent import AgentState, note_milestone, parse_milestone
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
