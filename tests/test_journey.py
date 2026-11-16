"""Where the agent has been (journey.py): names from facts a player knows, and the trail of map entries."""

from pokemon_agent import journey
from pokemon_agent.state import AgentState


def _pallet():
    st = AgentState(start_map=38)
    st.places = {0: "PALLET TOWN (outdoors)", 37: "PALLET TOWN (indoors: a building)", 38: "PALLET TOWN (indoors)",
                 39: "PALLET TOWN (indoors: a building)"}
    st.memory.map(38).warps[(7, 1, "right")] = (37, 7, 1)  # upstairs -> downstairs
    st.memory.map(37).warps[(2, 7, "down")] = (0, 5, 6)  # out of the house
    st.memory.map(0).warps[(5, 6, "up")] = (37, 2, 7)  # back in through the door at (5,5)
    st.memory.map(0).warps[(13, 6, "up")] = (39, 2, 7)  # the door at (13,5)
    st.sign_texts[0] = {"3,5": "BLUE's house", "11,5": "RED's house"}
    st.people_seen = {37: ["MOM"], 39: ["young woman", "red device on a table"]}
    return st


def test_maps_are_named_from_what_the_agent_knows():
    st = _pallet()
    assert journey.home(st) == {38, 37}
    assert journey.name(st, 38) == "map 38 (your home, where you started)"
    # the sign the agent read beside its own front door; the agent is never told its name, it can infer it
    assert journey.name(st, 37) == 'map 37 (your home; sign at its door: "BLUE\'s house"; MOM)'
    assert journey.name(st, 39) == 'map 39 (sign at its door: "RED\'s house"; young woman, red device on a table)'
    assert journey.name(st, 0) == "map 0 (PALLET TOWN)"


def test_the_trail_shows_walking_in_and_out_of_the_same_houses():
    st = _pallet()
    for mid, at in ((38, 1), (38, 2), (37, 3), (0, 15), (39, 31), (0, 34), (37, 35), (0, 40), (37, 44)):
        journey.note_visit(st, mid, at)
    assert [m for m, _ in st.visits] == [38, 37, 0, 39, 0, 37, 0, 37]  # repeats of the same map are one entry
    text = journey.trail(st, 4)
    assert text.startswith("Where you have been (map entries, oldest first):\n#34 map 0 (PALLET TOWN) -> #35 map 37")
    assert "Entered most often: map 37 x3, map 0 x3" in text
    assert AgentState.from_dict(st.to_dict()).visits == st.visits


def test_a_sign_names_the_building_whose_door_is_nearest_to_it():
    """RUN007 (20261116-120635): Pewter's gym sign stands 5 cells from the gym door, so with a 3-cell reach the gym
    was "a small room with a man in cap and no gym"; the agent beat the gym trainer and never walked up to BROCK."""
    st = AgentState()
    st.places = {2: "PEWTER CITY (outdoors)", 54: "PEWTER CITY (indoors: a building)",
                 56: "PEWTER CITY (indoors: a building)"}
    st.memory.map(2).warps[(16, 18, "up")] = (54, 4, 13)  # gym door (16,17)
    st.memory.map(2).warps[(23, 18, "up")] = (56, 3, 7)  # Mart door (23,17)
    st.sign_texts[2] = {"11,17": "PEWTER CITY / POKéMON GYM / LEADER: BROCK", "24,17": "All your item / POKéMON MART"}
    assert journey.door_sign(st, 54) == "PEWTER CITY / POKéMON GYM / LEADER: BROCK"
    assert journey.door_sign(st, 56) == "All your item / POKéMON MART"  # the Mart sign is nearer the Mart door
