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
    assert goals.parse(p["goals"]) == [("checked", "lab", "no Oak"), ("open", "talk to the girl", "")]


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
