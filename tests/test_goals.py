"""The goal system (goals.py): the agent writes its own goals in a GOALS section; code keeps them, their history and
whether something changed since a goal was checked or blocked. Follows the owner's two examples."""

from pokemon_agent import goals, planner
from pokemon_agent.state import AgentState, add_evidence, add_story


def _plan(state, n, block):
    goals.apply(state, planner.parse("CHECK: yes\nGOALS:\n" + block + "\nOBJECTIVE: x")["goals"], n)


def _statuses(state):
    return [(g["id"], g["status"], g["text"]) for g in state.goals]


def test_no_goal_is_written_by_code():
    st = AgentState()
    assert st.goals == [] and goals.needs_goals(st)
    assert goals.describe(st) == "Your goals: none yet. Write your own in GOALS." and goals.describe(st, False) == ""


def test_the_agents_own_goals_in_its_own_order():
    st = AgentState()
    _plan(st, 1, "active: Explore the house and talk to people")
    _plan(st, 9, '1. done: Explore the house and talk to people\n'
                 'active: Check the lab next door | Mom: "PROF.OAK, next door, is looking for you"\n'
                 "open: Explore the town")
    assert _statuses(st) == [(1, "done", "Explore the house and talk to people"),
                             (2, "active", "Check the lab next door"), (3, "open", "Explore the town")]
    assert st.goals[1]["note"] == 'Mom: "PROF.OAK, next door, is looking for you"'
    _plan(st, 30, "2. checked: Check the lab next door | no Oak inside, only aides\n3. open: Explore the town")
    assert [g["status"] for g in st.goals] == ["checked", "active"]  # the next open one is active; unmentioned done goes
    assert "nothing has changed since" in goals.describe(st)


def test_a_blocked_goal_is_worth_retrying_once_something_changed():
    st = AgentState()
    _plan(st, 300, "active: Go north out of Viridian\nopen: Explore the town")
    _plan(st, 310, "1. blocked: Go north out of Viridian | an old man lies on the road\n2. active: Explore the town")
    assert "[blocked at #310; nothing has changed since]" in goals.describe(st)
    add_story(st, "#330 entered a new building")
    add_evidence(st, 345, "bag gained OAK's PARCEL")
    text = goals.describe(st)
    assert "changed since: #330 entered a new building; #345 bag gained OAK's PARCEL: worth trying again" in text
    _plan(st, 346, "active: Deliver the parcel to Prof. Oak\n1. blocked: Go north out of Viridian\n2. done: Explore the town")
    picker = goals.describe(st, full=False)
    assert "- active: Deliver the parcel" in picker and "- blocked: Go north" in picker and "Explore the town" not in picker
    assert AgentState.from_dict(st.to_dict()).goals == st.goals


def test_dropped_goals_go_and_no_active_goal_asks_the_planner():
    st = AgentState()
    st.plan, st.plan_at = "x", 1
    _plan(st, 1, "active: Talk to the girl\nopen: Read the sign")
    _plan(st, 4, "1. done: Talk to the girl\n2. dropped: Read the sign")
    assert [g["status"] for g in st.goals] == ["done"] and goals.needs_goals(st)
    assert "update your goals" in planner.reason_to_plan(st, 5)


def test_goal_lines_do_not_clash_with_other_parts():
    p = planner.parse("CHECK: no: Oak is absent\nGOALS:\n1. checked: lab | no Oak\n- open: talk to the girl\n"
                      "OBJECTIVE: explore north\nNEXT: EXPLORE up")
    assert p["check"] == "no: Oak is absent" and p["objective"] == "explore north" and p["next"] == "EXPLORE up"
    assert goals.parse(p["goals"]) == [("checked", "lab", "no Oak", []), ("open", "talk to the girl", "", [])]


def test_line_numbers_are_positions_not_ids():
    """Run 20261115-221530: the planner renumbers its lines by position each time; matching by number merged
    "exit to Pallet Town" into the old goal 1 ("explore current room fully"). Goals are matched by wording."""
    st = AgentState()
    _plan(st, 1, "1. active: explore current room fully | find exit\n2. open: exit to Pallet Town overworld\n"
                 "3. open: get starter Pokémon from Oak's Lab")
    _plan(st, 5, "1. active: exit to Pallet Town overworld\n2. open: get starter Pokémon from Oak's Lab\n"
                 "3. done: explore current room fully")
    assert [(g["status"], g["text"]) for g in st.goals] == [
        ("active", "exit to Pallet Town overworld"), ("open", "get starter Pokémon from Oak's Lab"),
        ("done", "explore current room fully")]


def test_tried_approaches_accumulate_and_a_stuck_goal_is_reviewed():
    """Run 20261115-221815: "Get a starter Pokémon from Professor Oak" stayed active ~60 decisions while the agent
    re-entered its own house and RED's house; nothing recorded what had been tried."""
    from pokemon_agent import journey
    st = AgentState()
    st.plan, st.plan_at = "x", 10
    _plan(st, 10, "active: Find Professor Oak | Mom said he is next door | tried: house at (13,5)")
    _plan(st, 20, "active: Find Professor Oak | tried: house at (13,5); my house (5,5)")
    assert st.goals[0]["tried"] == ["house at (13,5)", "my house (5,5)"]
    for mid, at in ((0, 21), (37, 25), (0, 28), (39, 30), (0, 33), (37, 36)):
        journey.note_visit(st, mid, at)
    text = goals.describe(st)
    assert ("- active: Find Professor Oak [active since #10; maps entered since: map 0 x3, map 37 x2, map 39 x1; "
            "no progress since]\n    kept by code, do not copy: note: Mom said he is next door | tried: house at "
            "(13,5); my house (5,5)") in text
    assert goals.stuck(st, 30) is None
    st.heard["SQUIRTLE / used TACKLE!"] = 1  # battle pages are not conversations (RUN008 session 4)
    assert goals.stuck(st, 40) is not None
    st.goals[0]["reviewed"] = 0
    st.heard_on[0] = ["OAK: Hey! Wait!"]  # a cutscene's conversation while the goal was active: not stuck yet
    assert goals.stuck(st, 41) is None
    st.goals[0]["reviewed"] = 0
    why = planner.reason_to_plan(st, 41)
    assert why.startswith('your active goal "Find Professor Oak" has had no progress for 31 decisions')
    assert planner.reason_to_plan(st, 45) != why  # asked once per stretch


def test_tried_none_is_not_an_approach():
    st = AgentState()
    _plan(st, 1, "active: Exit the house | find the door | tried: none")
    assert st.goals[0]["tried"] == []


def test_a_cut_off_reply_keeps_the_goals_it_did_not_reach():
    """RUN006 (20261116-085942): 117 of 129 planner replies stopped at max_tokens inside GOALS, because the planner
    copied every goal's tried list each time; goals after the cut were dropped and the last line was half a goal."""
    st = AgentState()
    _plan(st, 1, "active: Deliver the parcel | tried: Route 1\nopen: Explore Route 22\nopen: Find the blackboard")
    _plan(st, 5, "active: Deliver the parcel | tried: Route 1; Viridian west\nopen: Explore Rou")  # whole: drops
    assert [g["text"] for g in st.goals] == ["Deliver the parcel", "Explore Route 22"]  # the blackboard dropped
    st = AgentState()
    _plan(st, 1, "active: Deliver the parcel\nopen: Explore Route 22\nopen: Find the blackboard")
    goals.apply(st, "- active: Deliver the parcel | tried: Viridian west\n- open: Explore Rou", 5, cut_off=True)
    assert [g["text"] for g in st.goals] == ["Deliver the parcel", "Explore Route 22", "Find the blackboard"]
    assert st.goals[0]["tried"] == ["Viridian west"]


def test_the_planner_writes_goals_after_its_plan():
    p = planner.parse("CHECK: yes\nOBJECTIVE: go south\nPLAN:\n1. GO 10 35 south edge\nNEXT: GO 10 35\n"
                      "EXPECT: Pallet Town\nGOALS:\n- active: Deliver the parcel\nLEARNED: x | because: \"y\"")
    assert p["next"] == "GO 10 35" and goals.parse(p["goals"]) == [("active", "Deliver the parcel", "", [])]
    assert planner.system_prompt("g").index("NEXT:") < planner.system_prompt("g").index("GOALS (last")


def test_tried_none_yet_is_not_an_approach():
    st = AgentState()
    _plan(st, 1, "active: Deliver the parcel | tried: none yet; go to (4,10)")
    _plan(st, 2, "active: Deliver the parcel | tried: (none yet)")
    assert st.goals[0]["tried"] == ["go to (4,10)"]


def test_both_roles_are_told_their_reply_limit_and_the_planner_when_it_was_cut_off():
    from pokemon_agent import prompt
    assert "cut off after 1000 tokens (about 600 words)" in planner.system_prompt("g", 1000)
    assert "cut off after 300 tokens (about 180 words)" in prompt.build_messages("ctx", [], "g", None, 300)[0]["content"]
    st = AgentState()
    st.plan, st.plan_at, st.plan_parts = "CHECK: yes\nGOALS:\n- active: Deli", 3, {"cut_off": True}
    assert "This reply was cut off at your length limit" in prompt._plan(None, st, [])


def test_exits_name_the_place_and_only_the_newest_tried_approaches_are_shown():
    from pokemon_agent.prompt import maps_summary
    st = AgentState()
    st.places = {0: "PALLET TOWN (outdoors)", 12: "ROUTE 1 (outdoors)", 40: "PALLET TOWN (indoors: a building)"}
    st.memory.map(12).warps[(10, 35, "down")] = (0, 10, 0)
    st.memory.map(0).warps[(12, 11, "up")] = (40, 5, 11)
    text = maps_summary(st)
    assert "(10,35) going down -> map 0 (PALLET TOWN)" in text and "-> map 40" in text and "map 40 (" not in text
    _plan(st, 1, "active: Deliver the parcel | tried: a; b; c; d; e; f")
    assert "tried: c; d; e; f (and 2 earlier)" in goals.describe(st)


def test_code_text_copied_back_from_the_goal_view_is_not_stored():
    """TEST-D069 (20261116-112804) end state: "note: note: y 31 wall ...", a note "nothing has changed since",
    tried items holding "[checked at #447; nothing has changed since]" and half phrases ("y 31 (not")."""
    st = AgentState()
    _plan(st, 1, "active: Explore the south-east | note: note: y 31 wall blocks x 24-34 | tried: go to (5,0) "
                 "(guard blocks) [checked at #447; nothing has changed since]; go to x 34, y 32 via x 21, y 31 "
                 "(not yet reached because the wall; none yet")
    g = st.goals[0]
    assert g["note"] == "y 31 wall blocks x 24-34"
    assert g["tried"] == ["go to (5,0) (guard blocks)", "go to x 34, y 32 via x 21, y 31"]
    _plan(st, 2, "active: Explore the south-east [active since #1; no progress since] | nothing has changed since "
                 "| tried: go to (5,0) (guard blocks) (and 4 earlier)")
    assert g["note"] == "y 31 wall blocks x 24-34" and len(g["tried"]) == 2  # nothing new was stored


def test_goals_saved_before_cleaning_are_tidied_on_load():
    st = AgentState()
    st.goals = [{"id": 1, "text": "Deliver the parcel", "status": "checked", "at": 1, "since": 1, "level": 0,
                 "note": "note: nothing has changed since",
                 "tried": ["none yet", "go to x 34, y 32 via x 21, y 31 (not", "nothing has",
                           "talk to girl again (nine times)", "only after the BOULDERBADGE]"]}]
    g = AgentState.from_dict(st.to_dict()).goals[0]
    assert g["note"] == ""
    assert g["tried"] == ["go to x 34, y 32 via x 21, y 31", "talk to girl again (nine times)",
                          "only after the BOULDERBADGE"]


def test_progress_restarts_the_stuck_clock_instead_of_ending_it():
    """RUN008 session 3 (20261116-154904): "Explore Viridian City and find the way on toward Route 2" stayed active
    for 170 decisions with the parcel undelivered; reaching Route 22 once (#456) meant it was never reviewed again."""
    st = AgentState()
    _plan(st, 369, "active: Explore Viridian City toward Route 2\nopen: Deliver OAK's PARCEL to Professor Oak")
    st.progress += 1  # #456 reached ROUTE 22
    assert goals.stuck(st, 456) is None
    assert goals.stuck(st, 480) is None
    why = goals.stuck(st, 486)
    assert why and "no progress for 30 decisions" in why


def test_code_status_text_copied_into_a_goal_is_removed():
    """RUN008: "Pokémon Center is behind door (21,9)?: changed since: ROUTE 22 reached: worth trying again"."""
    assert goals.parse("- checked: Pokémon Center is behind door (21,9)?: changed since: ROUTE 22 reached: worth "
                       "trying again | tried: door (21,9)") == [
        ("checked", "Pokémon Center is behind door (21,9)?", "", ["door (21,9)"])]
    assert goals.parse("- active: Find the gym active since #12; no progress since")[0][1] == "Find the gym"


def test_an_active_goal_naming_a_place_left_long_ago_says_so():
    """RUN009: "Explore VIRIDIAN CITY: find the Gym" stayed active ~1,000 decisions in Viridian Forest."""
    st = AgentState()
    st.places.update({1: "VIRIDIAN CITY (outdoors)", 13: "ROUTE 2 (outdoors)", 51: "VIRIDIAN FOREST (indoors: a cave)"})
    st.visits = [[1, 300], [13, 569], [51, 600]]
    _plan(st, 300, "active: Explore VIRIDIAN CITY: find the Gym")
    st.decisions = 590
    assert "you left" not in goals.describe(st)  # only 21 decisions ago
    st.decisions = 900
    assert "you left VIRIDIAN CITY at #569, now in VIRIDIAN FOREST; " in goals.describe(st)
    _plan(st, 901, "active: Reach PEWTER CITY through VIRIDIAN FOREST")
    assert "you left" not in goals.describe(st)  # names where it is (and a place never visited)


def test_planner_view_of_maps_and_goals_stays_bounded_on_a_long_game():
    """RUN009 at Mt. Moon: the planner's maps section was 8.8k characters and grew with every map and conversation;
    150 maps in 40 places with 30 conversations each must not grow it past what 8 places hold."""
    from pokemon_agent import prompt
    from types import SimpleNamespace
    st = AgentState()
    for mid in range(150):
        st.places[mid] = f"PLACE {mid // 4} (outdoors)" if mid % 4 == 0 else f"PLACE {mid // 4} (indoors: a building)"
        st.memory.map(mid).arrivals = 1
        st.entered_at[mid] = mid
        st.heard_on[mid] = [f"conversation {k} " + "x" * 300 for k in range(30)]
    obs = SimpleNamespace(nav=SimpleNamespace(map_id=149))
    text = prompt._maps_all(obs, st, [])
    assert len(text) < 9000
    assert "Earlier places: PLACE 27 (4 maps)" in text and "PLACE 0 (" in text and "(and 26 earlier)" in text
    for k in range(10):
        _plan(st, k + 1, "\n".join(f"done: Goal {j}" for j in range(k + 1)))
    view = goals.describe(st)
    assert "done: Goal 9" in view and "done: Goal 0" not in view and "(and 7 more done goals)" in view


def test_a_goal_reviewed_three_times_without_progress_is_parked_and_the_next_open_goal_starts():
    """RUN010 (20261118-163249): "Obtain Pokédex and Poké Balls" stayed active through 10 stuck reviews (~1,000
    decisions) while the open goal "Begin journey through Route 1 toward Viridian City" never started."""
    st = AgentState()
    block = "active: Obtain Pokédex and Poké Balls\nopen: Begin journey through Route 1 toward Viridian City"
    _plan(st, 200, block)
    assert goals.stuck(st, 230) and goals.stuck(st, 260)
    _plan(st, 261, block)  # the planner keeps it active after each review
    why = goals.stuck(st, 291)
    assert 'code marked it blocked' in why and '"Begin journey through Route 1 toward Viridian City" is now active' in why
    assert [g["status"] for g in st.goals] == ["blocked", "active"]
    _plan(st, 292, block)  # copied again: stays parked while nothing has changed
    assert [g["status"] for g in st.goals] == ["blocked", "active"]
    assert "nothing has changed since" in goals.describe(st)
    st.decisions = 301
    add_story(st, "#300 reached VIRIDIAN CITY")
    _plan(st, 301, block)  # new, but nothing it names (TEST-P1 walked back to Oak here): still parked
    assert [g["status"] for g in st.goals] == ["blocked", "active"]
    assert "nothing has changed since" in goals.describe(st)
    add_story(st, "#305 OAK: Here is your POKéDEX")
    assert "worth trying again" in goals.describe(st)
    _plan(st, 306, block)  # related progress: the planner may take it up again
    assert [g["status"] for g in st.goals] == ["active", "open"]


def test_a_parked_goal_comes_back_on_any_progress_after_a_long_while():
    st = AgentState()
    block = "active: Find the gym leader\nopen: Train on Route 1"
    _plan(st, 10, block)
    for n in (40, 70, 100):
        goals.stuck(st, n)
    assert st.goals[0]["status"] == "blocked"
    st.decisions = 100 + goals.PARK_HOLD - 1
    add_story(st, f"#{st.decisions} reached PEWTER CITY")
    _plan(st, st.decisions, block)
    assert st.goals[0]["status"] == "blocked"
    st.decisions += 1
    _plan(st, st.decisions, block)
    assert st.goals[0]["status"] == "active"


def test_a_sign_read_again_says_how_often_on_its_option():
    """RUN010: the Route 1 sign was read 32 times (the plan kept naming it); nothing on the option said so."""
    from pokemon_agent.agent import read_note
    from pokemon_agent.options import Option
    from pokemon_agent.state import end_talk
    st = AgentState()
    sign = Option("talk", "sign", (9, 27))
    assert read_note(sign, st, 12) == sign
    for n in (10, 20):
        st.reading, st.talk = (12, 9, 27), ["ROUTE 1", "PALLET TOWN -", "VIRIDIAN CITY"]
        end_talk(st, n, 12)
    assert read_note(sign, st, 12).label.endswith("(read 2 times already: the same text each time)")
    assert read_note(sign, st, 0) == sign and read_note(Option("talk", "sign", (3, 5)), st, 12).note == ""


def test_the_flee_page_is_not_a_conversation_heard_on_the_map():
    """RUN010: "Got away safely!" was listed under Route 1's "heard here" (and counted as a new conversation)."""
    from pokemon_agent.state import end_talk
    st = AgentState()
    st.talk = ["Got away safely!"]
    end_talk(st, 5, 12)
    assert st.heard_on.get(12, []) == []
