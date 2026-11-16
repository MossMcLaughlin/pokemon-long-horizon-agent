"""The goal system (goals.py), following the owner's two examples: Mom -> Oak's lab checked -> explore,
and the Viridian road blocked until the parcel arrives."""

from pokemon_agent import goals, planner
from pokemon_agent.state import AgentState, add_evidence, add_story


def _plan(state, n, *lines):
    goals.apply(state, planner.parse("CHECK: yes\n" + "\n".join(lines)), n)


def test_start_explores_then_follows_a_lead_then_explores_again_when_it_was_not_there():
    st = AgentState()
    goals.ensure(st)
    assert [(g["id"], g["status"]) for g in st.goals] == [(0, "active")]  # nothing known: explore
    _plan(st, 9, 'GOAL: Find Prof. Oak next door | because: "PROF.OAK, next door, is looking for you."', "ACTIVE: 1")
    assert [(g["id"], g["status"]) for g in st.goals] == [(0, "open"), (1, "active")]
    assert st.goals[1]["why"] == "PROF.OAK, next door, is looking for you."
    _plan(st, 30, "CHECKED: 1 Oak's lab: Oak is not there")
    assert [(g["id"], g["status"]) for g in st.goals] == [(0, "active"), (1, "checked")]  # back to exploring
    text = goals.describe(st)
    assert "[0] ACTIVE: Explore" in text
    assert "[1] CHECKED: Find Prof. Oak next door (Oak's lab: Oak is not there)" in text
    assert "nothing has changed since: do not retry yet" in text
    _plan(st, 41, "DONE: 1")  # Oak found up north
    assert goals._by_id(st, 1)["status"] == "done"


def test_a_blocked_goal_is_worth_retrying_once_something_changed():
    st = AgentState()
    goals.ensure(st)
    _plan(st, 300, "GOAL: Go north to the next town", "ACTIVE: 1")
    _plan(st, 310, "BLOCKED: 1 an old man lies on the road and will not move")
    assert "do not retry yet" in goals.describe(st)
    add_story(st, "#330 reached VIRIDIAN CITY")  # before the block: already counted? no, after it
    add_evidence(st, 345, "bag gained OAK's PARCEL")
    text = goals.describe(st)
    assert "changed since: #330 reached VIRIDIAN CITY; #345 bag gained OAK's PARCEL: worth trying again" in text
    _plan(st, 346, 'GOAL: Deliver the parcel to Prof. Oak | because: "please take this to PROF.OAK"', "ACTIVE: 2")
    picker = goals.describe(st, full=False)
    assert "[2] ACTIVE: Deliver the parcel" in picker and "[1] BLOCKED" in picker and "Explore" not in picker
    assert AgentState.from_dict(st.to_dict()).goals == st.goals


def test_goal_lines_parse_without_clashing_with_check():
    p = planner.parse("CHECK: no: Oak is absent\nCHECKED: 1 lab, no Oak\nGOAL: talk to the girl\nDONE: 2")
    assert p["check"] == "no: Oak is absent" and p["checked"] == ["1 lab, no Oak"]
    assert p["goal"] == ["talk to the girl"] and p["done"] == ["2"]
    st = AgentState()
    goals.ensure(st)
    _plan(st, 5, "DONE: 0")  # exploring is never done
    assert st.goals[0]["status"] == "active"
