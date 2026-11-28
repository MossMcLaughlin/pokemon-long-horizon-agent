"""Official run statistics (benchmark.py): milestones checked by code, each with a snapshot of the run's numbers."""

import json

from pokemon_agent import benchmark
from pokemon_agent.environment import Observation
from pokemon_agent.rom_profile import Nav, PartyMon
from pokemon_agent.state import AgentState


def _obs(party=(), bag=(), map_id=0):
    return Observation((0, 0), 0, "overworld", Nav("current", map_id, 5, 5, "up", "none"), None,
                       party=tuple(PartyMon(n, lv, 20, 20, "OK", ()) for n, lv in party), bag=tuple(bag), money=3000)


def test_milestones_are_checked_by_code_once_each_with_stats():
    st = AgentState()
    counters = {"model_calls": 12, "calls_choose": 9, "calls_plan": 3, "prompt_tokens": 30000,
                "completion_tokens": 900, "cost_usd": 0.0123, "frames": 36000, "wall_ms": 120000}
    assert benchmark.check(st, _obs(), 1, counters) == []
    (rec,) = benchmark.check(st, _obs([("SQUIRTLE", 5)]), 64, counters)
    assert rec["id"] == "starter" and rec["status"] == "confirmed" and rec["decision"] == 64
    s = rec["stats"]
    assert (s["game_time_min"], s["wall_time_min"], s["calls_by_role"], s["cost_usd"]) == (10.0, 2.0,
                                                                                          {"choose": 9, "plan": 3}, 0.0123)
    assert s["party"] == ["SQUIRTLE L5"]
    assert benchmark.check(st, _obs([("SQUIRTLE", 5)]), 65, counters) == []  # once each


def test_every_kind_of_milestone():
    st = AgentState()
    st.battles = ["#120-126 wild battle vs RATTATA: won; moves used: TACKLE x2",
                  "#130-140 trainer battle vs RED (BULBASAUR): won; moves used: TACKLE x5",
                  "#150-160 wild battle vs PIDGEY: caught it; moves used: ITEM x1"]
    st.heard = {"BLUE got / POKéDEX from OAK!": 1, "BLUE received / the BOULDERBADGE!": 1}
    st.story = ["#300 reached VIRIDIAN CITY"]
    six = [("WARTORTLE", 31), ("PIDGEY", 12), ("RATTATA", 9), ("CATERPIE", 7), ("ODDISH", 14), ("NIDORAN♂", 20)]
    ids = {r["id"] for r in benchmark.check(st, _obs(six, [("OAK's PARCEL", 1)]), 400, {})}
    assert ids == {"starter", "first_wild_win", "first_trainer_win", "first_catch", "party_6", "level_20", "level_30",
                   "parcel_received", "pokedex", "badge_boulderbadge", "town_viridian_city"}
    (rec,) = benchmark.check(st, _obs(six), 420, {})  # the parcel left the bag
    assert rec["id"] == "parcel_delivered"
    st.heard["MISTY: You can have the / CASCADEBADGE to / show you beat me!"] = 1  # no "received" line (RUN011 #10431)
    assert [r["id"] for r in benchmark.check(st, _obs(six), 430, {})] == ["badge_cascadebadge"]


def test_report_files(tmp_path):
    st = AgentState(run_name="RUN001")
    benchmark.check(st, _obs([("CHARMANDER", 5)]), 64, {"model_calls": 30, "cost_usd": 0.05})
    benchmark.write(tmp_path, {"run_id": "20261116-120000", "code_commit": "abc1234",
                               "models": {"choose": "a", "plan": "b"}}, st, {"model_calls": 30})
    data = json.loads((tmp_path / "benchmark.json").read_text())
    assert data["run_name"] == "RUN001" and data["milestones"][0]["id"] == "starter"
    md = (tmp_path / "benchmark.md").read_text()
    assert md.startswith("# RUN001 (session 20261116-120000)") and "| Got a starter Pokémon | 64 |" in md


def test_starter_waits_for_the_pokemons_data():
    """RUN001: the starter milestone was recorded with "??????????? L0", before the game wrote the new Pokémon."""
    st = AgentState()
    assert benchmark.check(st, _obs([("???????????", 0)]), 59, {}) == []
    assert [r["id"] for r in benchmark.check(st, _obs([("CHARMANDER", 5)]), 60, {})] == ["starter"]
