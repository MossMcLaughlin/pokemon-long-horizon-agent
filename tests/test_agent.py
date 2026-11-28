from pokemon_agent.options import legal_options, Option, parse_choice
from pokemon_agent.state import AgentState
from pokemon_agent.environment import Observation
from pokemon_agent.rom_profile import Nav
from pokemon_agent.screen import decode


def test_parse_choice():
    assert parse_choice("2", 3) == 1 and parse_choice(" 3. ", 3) == 2
    assert parse_choice("Go down to find the door at x 3.\nANSWER: 3", 3) == 2
    assert parse_choice("answer: 1", 3) == 0
    assert parse_choice("I pick 3 at x 5", 3) is None  # numbers in prose are not answers
    assert parse_choice("ANSWER: 4", 3) is None and parse_choice("none", 3) is None and parse_choice("", 3) is None


def test_overworld_options():
    obs = Observation((0, 0), 0, "overworld", Nav("current", 1, 2, 3, "up", "none"), decode(bytes([0x10] * 360)))
    labels = [o.label for o in legal_options(obs)]
    assert labels == ["step up", "step down", "step left", "step right", "press a", "press start"]


def test_dialogue_has_single_option():
    obs = Observation((0, 0), 0, "dialogue", Nav("current"), None)
    assert legal_options(obs) == [Option("advance")]


def test_choose_attaches_screenshot_when_role_has_vision(tmp_path):
    import numpy as np

    from pokemon_agent.agent import choose
    from pokemon_agent.models import Models
    from pokemon_agent.runlog import RunLog

    sent = []

    class T:
        def post(self, url, headers, body, timeout):
            sent.append(body)
            return 200, {}, {"choices": [{"message": {"content": "Explore first.\nANSWER: 2"}}], "usage": {}}

    cfg = {"budget": {}, "providers": {"p": {"base_url": "http://x", "api_key_env": ""}},
           "roles": {"choose": {"provider": "p", "model": "m:free", "vision": True}}}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 1, 2, 3, "up", "none"), decode(bytes([0x10] * 360)))
    opts = legal_options(obs)
    option, _ = choose(Models(cfg, transport=T()), RunLog(tmp_path, {}, run_id="r"), obs, opts, AgentState(),
                       image=np.zeros((144, 160, 4), np.uint8))
    content = sent[0]["messages"][1]["content"]
    assert option == opts[1] and content[0]["type"] == "text" and content[1]["image_url"]["url"].startswith("data:image/png")


def test_exits_are_counted_per_map_not_per_cell():
    from pokemon_agent.options import Option, pick_key
    warp = Option("warp", target=(6, 1, "right", 38))
    assert pick_key(("overworld", 37, 7, 1), warp) == pick_key(("overworld", 37, 5, 3), warp)
    step = Option("step", "up")
    assert pick_key(("overworld", 37, 7, 1), step) != pick_key(("overworld", 37, 5, 3), step)


def _overworld(x=5, y=6, map_id=0):
    return Observation((0, 0), 0, "overworld", Nav("current", map_id, x, y, "down", "none"), decode(bytes([0x10] * 360)))


def test_go_answers_resolve_only_to_visible_cells():
    from pokemon_agent.options import parse_go, resolve
    from pokemon_agent.memory import SpatialMemory
    assert parse_go("door below\nANSWER: GO 5 5") == (5, 5) and parse_go("ANSWER: GO (3, 8)") == (3, 8)
    assert parse_go("ANSWER: go x 4, y 9") == (4, 9) and parse_go("ANSWER: 3") is None
    obs = _overworld()
    opts = legal_options(obs, SpatialMemory())
    assert Option("go") in opts and opts[0] != Option("go")  # the free GO is not the first number
    assert resolve("ANSWER: GO 5 5", opts, obs) == (Option("go", target=(5, 5)), "")
    assert "already standing" in resolve("ANSWER: GO 5 6", opts, obs)[1]  # where you stand
    assert resolve("ANSWER: GO 12 6", opts, obs)[0] == Option("go", target=(12, 6))  # off screen but near
    assert "too far" in resolve("ANSWER: GO 40 6", opts, obs)[1]
    assert parse_go("ANSWER: GO x y 12 y 14") == (12, 14)
    n = opts.index(Option("go")) + 1
    assert resolve(f"ANSWER: {n}", opts, obs) == (None, "Give the cell: ANSWER: GO x y.")  # template only
    assert resolve("ANSWER: 2", opts, obs) == (opts[1], "")  # explore up, with its reach note
    assert resolve("ANSWER: explore up", opts, obs)[0].key == Option("explore", "up").key
    mem = SpatialMemory()
    mem.map(obs.nav.map_id).seen[(12, 6)] = "#"  # remembered wall off screen
    assert "is blocked" in resolve("ANSWER: GO 12 6", opts, obs, mem)[1]


def test_describe_includes_arrival_maps_plan_and_events():
    from pokemon_agent.prompt import describe
    st = AgentState(start_map=38)
    st.memory.map(37).warps[(3, 7, "down")] = (0, 5, 6)
    st.memory.map(0).arrivals = 1
    st.memory.map(0).visited |= {(5, 6), (10, 1), (11, 2)}
    st.arrived = [0, 37, 4, 5, 6]
    st.plan, st.plan_at = "NEXT: the house to the right", 4
    st.events = ["#4 map 37 -> map 0 at x 5, y 6 (first visit)"]
    st.decisions = 6
    plan_view = describe(_overworld(), st, role="plan")
    assert "You came onto map 0 from map 37 at decision 4" in plan_view and "first visit" in plan_view
    assert "map 37: 0 cells walked, entered 0 times; exits: (3,7) going down -> map 0" in plan_view
    assert "map 0: 3 cells walked (x 5-11, y 1-6), entered 1 times" in plan_view  # how far you got (RUN010)
    assert "Current plan (from the planner, decision 4, 3 decisions ago):\nNEXT: the house to the right" in plan_view
    assert "Recent events:\n#4 map 37 -> map 0" in plan_view
    pick_view = describe(_overworld(), st)  # the picker: no journal, and only the maps here / behind visible doors
    assert "Recent events" not in pick_view and "\nmap 37:" not in pick_view and "\nmap 0:" in pick_view
    st.events = [f"#{i} event" for i in range(30)]
    plan_view = describe(_overworld(), st, role="plan")
    assert "#9 event" not in plan_view and all(f"#{i} event" in plan_view for i in range(10, 30))  # the last 20


def test_planner_triggers():
    from pokemon_agent import planner
    st = AgentState()
    assert planner.reason_to_plan(st, 1) == "start of run"
    st.plan, st.plan_at, st.stall_since = "x", 1, 1
    assert planner.reason_to_plan(st, 2) is None
    new_map = {"new_map": "arrived on a map for the first time"}
    assert planner.reason_to_plan(st, 2, new_map) == "arrived on a map for the first time"
    assert planner.reason_to_plan(st, 2, new_map | {"replan": "the picker reports: x"}) == "the picker reports: x"
    assert planner.reason_to_plan(st, 1 + planner.PLAN_EVERY, {}) is not None
    st.no_progress = planner.STUCK_AFTER
    assert planner.reason_to_plan(st, 3) is None  # planned 2 decisions ago
    assert "without moving" in planner.reason_to_plan(st, 1 + planner.STUCK_AFTER)


def test_walking_back_and_forth_counts_as_stalled():
    from pokemon_agent import planner
    from pokemon_agent.state import note_changes
    st = AgentState()
    st.plan, st.plan_at = "x", 1
    for n in range(1, 9):  # two cells, walked again and again: nothing new
        st.memory.map(0).visited |= {(1, 1), (1, 2)}
        note_changes(st, _overworld(), n, None, None, {})
        if n == 1 + planner.STALLED_AFTER:
            assert "nothing new reached for 6 decisions" in planner.reason_to_plan(st, n)
        elif n < 1 + planner.STALLED_AFTER:
            assert planner.reason_to_plan(st, n) is None


def test_battle_end_and_party_change_trigger_once_and_go_into_the_story():
    from pokemon_agent.environment import Observation
    from pokemon_agent.rom_profile import Nav, PartyMon
    from pokemon_agent.state import note_changes
    st, pending = AgentState(), {}
    mon = (PartyMon("CHARMANDER", 6, 12, 22, "OK", ()),)
    battle = Observation((0, 0), 0, "battle", Nav("current", 40, 5, 3, "down", "trainer"), None, party=mon)
    after = Observation((0, 0), 0, "overworld", Nav("current", 40, 5, 3, "down", "none"), None, party=mon)
    note_changes(st, battle, 5, 1, 0, pending)
    assert "party" in pending and st.story == ["#5 party size 0 -> 1 (CHARMANDER)"]
    from pokemon_agent.options import Option, Outcome
    from pokemon_agent.state import note_result
    mon = (PartyMon("CHARMANDER", 6, 12, 22, "OK", (("SCRATCH", 30),)),)
    battle = Observation((0, 0), 0, "menu", Nav("current", 40, 5, 3, "down", "trainer"), None, party=mon)
    note_result(st, Option("advance"), Outcome("completed", "page_advanced", 1, (), pages=(
        "RED wants / to fight!", "RED sent / out SQUIRTLE!")), battle, 5)
    for _ in range(2):
        note_result(st, Option("select", "SCRATCH"), Outcome("completed", "option_confirmed", 1, (), pages=(
            "CHARMANDER / used SCRATCH!", "Critical hit!")), battle, 5)
    note_result(st, Option("advance"), Outcome("completed", "page_advanced", 1, (), pages=(
        "Enemy SQUIRTLE / fainted!", "CHARMANDER gained / 33 EXP. Points!", "BLUE defeated / RED!")), battle, 5)
    note_changes(st, after, 6, 1, 1, pending)
    line = ("#5-5 trainer battle vs RED (SQUIRTLE): won; moves used: SCRATCH x2; game said: critical hit x2; "
            "party after: CHARMANDER 12/22")
    assert pending["battle"] == f"a battle just ended: {line}" and st.story[-1] == line and st.battles == [line]
    assert st.evidence == [{"at": 6, "text": "trainer battle won"}] and st.battle is None
    note_changes(st, after, 7, 1, 1, pending)
    assert len(st.story) == 2  # once each


def test_door_labels():
    from pokemon_agent.prompt import door_targets, grid_marks
    from pokemon_agent.screen_map import ScreenMap
    st = AgentState()
    st.memory.map(0).warps[(5, 6, "up")] = (37, 2, 7)  # walked back in through the door at (5,5)
    st.arrived = [0, 37, 2, 5, 6]
    assert door_targets(st, 0)[(5, 5)] == 37
    smap = ScreenMap(5, 6, {(5, 5): "D", (13, 5): "D", (5, 6): "."})
    assert grid_marks(st, 0, smap) == {(5, 5): ">37", (13, 5): "D"}


def test_go_routes_are_planned_before_moving_and_unseen_ground_only_near_by():
    """Owner, after RUN009: GO to an impossible cell wandered for dozens of steps. Routes now run over seen cells
    (any distance), or through unseen ones within 2x the screen; otherwise there is no route at all."""
    from pokemon_agent.memory import SpatialMemory
    mem = SpatialMemory()
    m = mem.map(1)
    m.seen.update({(x, y): "." for x in range(0, 40) for y in range(0, 3)})
    m.seen.update({(x, 3): "#" for x in range(0, 40)})  # a fence below the seen strip
    assert mem.route(1, (2, 2), (38, 0)) is not None  # far, but over seen ground
    assert mem.route(1, (2, 2), (5, 8)) is None  # straight through the fence: no seen way, unseen only past it
    m.seen.pop((9, 3))  # a gap in the fence never seen (it bends off screen)
    assert mem.route(1, (2, 2), (9, 6)) is not None  # through the unseen gap, 7 cells away
    m.seen.update({(30, y): "#" for y in range(4, 30)})
    assert mem.route(1, (2, 2), (9, 25)) is None  # 23 rows down through ground never seen: too far to guess
    m.blocked[(8, 2, "right")] = m.blocked[(8, 1, "right")] = m.blocked[(8, 0, "right")] = 2
    assert mem.route(1, (2, 2), (38, 0)) is not None  # every way past x 8 bumped twice: tried as a last resort (D-108)
    m.walls.update({(8, y, "right") for y in range(3)})
    assert mem.route(1, (2, 2), (38, 0)) is None  # walls (the game's tile pairs) are never crossed


def test_conversation_is_collected_shown_and_triggers_planner():
    from pokemon_agent import planner
    from pokemon_agent.options import Outcome
    from pokemon_agent.prompt import describe
    from pokemon_agent.state import end_talk, journal
    st = AgentState()
    obs = _overworld()
    for n, page in enumerate(["OAK: Hey! Wait! / Don't go out!", "It's unsafe! / Wild POKéMON live in tall grass!"], 3):
        journal(st, obs, obs.nav, n, Outcome("completed", "page_advanced", 10, ("a",), pages=(page,)))
    assert "Conversation so far: OAK: Hey! Wait!" in describe(obs, st)
    assert end_talk(st, 4, 0) and not end_talk(st, 5, 0)
    st.decisions = 5
    text = describe(obs, st, role="plan")
    assert "Last conversation (decisions 3-4, map 0), every page in order:\nOAK: Hey! Wait! / Don't go out! / It's unsafe!" in text
    assert "#3-4 conversation (2 pages)" in text
    st.plan, st.plan_at = "x", 1
    assert "conversation just ended" in planner.reason_to_plan(st, 6, {"talk": "a new conversation just ended"})
    assert planner.reason_to_plan(st, 5, {"talk": "a new conversation just ended"}) is None  # it may go on: wait
    assert AgentState.from_dict(st.to_dict()).last_talk == st.last_talk


def test_repeated_conversation_and_reach_notes():
    from pokemon_agent.options import Outcome, _reach_note
    from pokemon_agent.prompt import describe
    from pokemon_agent.state import end_talk, journal
    st = AgentState()
    obs = _overworld()
    for n in (3, 6):
        journal(st, obs, obs.nav, n, Outcome("completed", "page_advanced", 10, ("a",), pages=("I'm raising / POKéMON too!",)))
        end_talk(st, n, 0)
    st.decisions = 6
    assert "You have now heard exactly this 2 times." in describe(obs, st)
    assert "heard 2 times now: nothing new" in st.events[-1]
    assert _reach_note({(5, 6), (5, 5), (7, 9)}, "up") == "(never walked up past y 5 on this map)"
    assert _reach_note({(5, 6), (7, 9)}, "right") == "(never walked right past x 7 on this map)"


def test_maps_summary_shows_text_heard():
    from pokemon_agent.prompt import maps_summary
    from pokemon_agent.state import AgentState, end_talk

    s = AgentState(goal="g")
    s.memory.map(0).arrivals = 1
    s.memory.map(37).arrivals = 1
    s.talk = ["PALLET TOWN", "Shades of your journey await!"]
    end_talk(s, 5, 0)
    line0, line37 = maps_summary(s).splitlines()
    assert 'heard here: "PALLET TOWN / Shades' in line0 and "heard" not in line37
    assert AgentState.from_dict(s.to_dict()).heard_on == s.heard_on


def test_people_are_described_offered_as_talk_and_talk_x_y_parses():
    from pokemon_agent.options import legal_options, resolve
    from pokemon_agent.prompt import describe
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.rom_profile import Nav, Place
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap

    cells = {(x, y): "." for x in range(-2, 8) for y in range(-2, 7)} | {(3, 1): "P", (0, 0): "#"}
    smap = ScreenMap(2, 2, cells, {(3, 1): "MOM, facing left"})
    obs = Observation((0, 0), 0, "overworld", Nav("current", 37, 2, 2, "up", "none"), decode(bytes([0x10] * 360)),
                      smap, (), Place("PALLET TOWN", 2, 11))
    text = describe(obs)
    assert "Location (as the Town Map names it): PALLET TOWN (indoors" in text
    assert "People and objects on screen: (3,1) MOM, facing left" in text
    opts = legal_options(obs, SpatialMemory())
    talk = [o for o in opts if o.kind == "talk"]
    assert [o.label.split(" (")[0] for o in talk] == ["talk to the MOM at x 3, y 1"]
    assert resolve("ANSWER: TALK 3 1", opts, obs)[0] == talk[0]
    sign, _ = resolve("ANSWER: TALK 0, 0", opts, obs)
    assert (sign.kind, sign.arg, sign.target) == ("talk", "thing", (0, 0))
    assert resolve("ANSWER: TALK 40 40", opts, obs)[0] is None


def test_signs_are_offered_to_read_and_not_as_go_targets():
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import legal_options, resolve
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap

    cells = {(x, y): "." for x in range(-2, 8) for y in range(-2, 7)} | {(4, 1): "S"}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 0, 2, 2, "up", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(2, 2, cells))
    opts = legal_options(obs, SpatialMemory())
    read = [o for o in opts if o.kind == "talk"]
    assert [o.label.split(" (")[0] for o in read] == ["read the sign at x 4, y 1"]
    assert resolve("ANSWER: GO 4 1", opts, obs)[0] == read[0]  # walking onto a sign means reading it
    assert resolve("ANSWER: TALK 4 1", opts, obs)[0] == read[0]


def test_door_line_says_what_is_known_about_where_it_leads():
    from pokemon_agent.prompt import describe
    from pokemon_agent.screen_map import ScreenMap

    st = AgentState()
    st.places[39] = "PALLET TOWN (indoors: a building, cave or other inside area)"
    st.heard_on[39] = ["Hi BLUE! / RED is out at / Grandpa's lab."]
    cells = {(x, y): "." for x in range(9, 19) for y in range(2, 11)} | {(13, 4): "D"}
    obs = _overworld()
    obs = obs.__class__(obs.ref, obs.frame_count, "overworld", obs.nav.__class__("current", 0, 13, 6, "up", "none"),
                        obs.screen, ScreenMap(13, 6, cells))
    st.memory.map(0).warps = {(13, 5, "up"): (39, 3, 7)}  # the door cell is (13, 4)
    assert ('(13,4) leads to map 39 (PALLET TOWN (indoors: a building, cave or other inside area); '
            'heard there: "Hi BLUE! / RED is out at / Grandpa\'s lab.")') in describe(obs, st)


def test_open_cells_past_the_top_edge_are_called_out():
    from pokemon_agent.prompt import _edges
    from pokemon_agent.screen_map import ScreenMap

    cells = {(x, y): "#" for x in range(1, 11) for y in range(-2, 7)} | {(10, y): "." for y in range(-2, 3)}
    cells |= {(x, 2): "." for x in range(5, 11)} | {(4, -1): "."}  # (4,-1) is open but behind trees
    assert _edges(ScreenMap(5, 2, cells)) == ("Past this map's edge, the next area is open to the north (y below 0) "
                                              "at (10,-1). Walking onto those cells leaves this map.")
    assert _edges(ScreenMap(5, 8, {(5, 8): "."})) == ""


def test_signs_read_and_people_seen_are_remembered_per_map():
    from pokemon_agent.environment import Observation
    from pokemon_agent.prompt import _about, describe, maps_summary
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap
    from pokemon_agent.state import end_talk, note_screen

    st = AgentState()
    inside = ScreenMap(2, 2, {(2, 2): "."}, {(3, 3): "young woman, facing down", (4, 3): "red device on a table, facing up"})
    note_screen(st, Observation((0, 0), 0, "overworld", Nav("current", 39, 2, 2, "up", "none"), None, inside))
    st.memory.map(39).arrivals = 1
    assert _about(st, 39) == (" (seen there: young woman (last seen at (3,3), #0), "
                              "red device on a table (last seen at (4,3), #0))")

    st.reading, st.talk = [0, 11, 5], ["RED's house"]  # the talk skill opened the sign at (11,5) on map 0
    end_talk(st, 5, 0)
    assert st.sign_texts == {0: {"11,5": "RED's house"}} and st.reading is None
    st.memory.map(0).arrivals = 1
    assert '; signs: (11,5) "RED\'s house"' in maps_summary(st)
    cells = {(x, y): "." for x in range(6, 16) for y in range(2, 11)} | {(11, 5): "S", (13, 9): "S"}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 0, 10, 6, "up", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(10, 6, cells))
    assert 'Signs on screen: (11,5) says "RED\'s house"; (13,9) not read yet' in describe(obs, st)
    assert AgentState.from_dict(st.to_dict()).sign_texts == st.sign_texts


def test_explore_is_offered_only_toward_unseen_open_edges_and_says_when_it_leaves_the_map():
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import legal_options
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap

    def explores(smap, mem):
        obs = Observation((0, 0), 0, "overworld", Nav("current", 0, smap.x, smap.y, "up", "none"),
                          decode(bytes([0x10] * 360)), smap)
        return {o.arg: o.note for o in legal_options(obs, mem) if o.kind == "explore"}

    # a room fully in view: walls on every screen edge
    room = {(x, y): "#" if x in (1, 10) or y in (2, 10) else "." for x in range(1, 11) for y in range(2, 11)}
    assert explores(ScreenMap(5, 6, room), SpatialMemory()) == {}
    # a town: open to the north past the map edge (x 5, y < 0), and to the east
    town = {(x, y): "." for x in range(1, 11) for y in range(-2, 7)}
    town |= {(x, 0): "#" for x in range(1, 11) if x != 5}
    mem = SpatialMemory()
    got = explores(ScreenMap(5, 2, town), mem)
    assert "leads to the next area" in got["up"] and "next area" not in got["right"]
    mem.map(0).seen |= {(11, y): "#" for y in range(-2, 7)}  # east beyond the edge already seen: a wall
    assert "right" not in explores(ScreenMap(5, 2, town), mem)


def test_failed_plan_waits_before_retrying():
    from pokemon_agent import planner
    st = AgentState()
    st.plan, st.plan_at, st.plan_failed_at = "x", 1, 10
    pending = {"new_map": "arrived on a map for the first time"}
    assert planner.reason_to_plan(st, 11, pending) is None  # just failed: wait
    assert planner.reason_to_plan(st, 10 + planner.RETRY_AFTER, pending) == "arrived on a map for the first time"


def test_scrolled_page_lines_are_kept_once():
    from pokemon_agent.options import Outcome
    from pokemon_agent.state import end_talk, journal

    st = AgentState()
    obs = _overworld()
    for page in ("MOM: Right. / All boys leave", "All boys leave / home some day.", "home some day. / It said so on TV."):
        journal(st, obs, obs.nav, 1, Outcome("completed", "page_advanced", 0, (), pages=(page,)))
    end_talk(st, 2, 1)
    assert st.last_talk["text"] == "MOM: Right. / All boys leave / home some day. / It said so on TV."


def test_short_labels_and_section_sizes():
    from pokemon_agent.prompt import sections, sizes

    explore = Option("explore", "up", note="(never walked up past y 2 on this map)")
    assert explore.short == "explore up" and Option("go", target=(3, 4)).short == "go to x 3, y 4"
    parts = sections(_overworld(), AgentState(), "choose")
    assert sizes(parts) == {name: len(text) for name, text in parts} and "where" in sizes(parts)


GOOD_PLAN = """CHECK: no: map 39 is fully seen and Oak is not there
SITUATION: Outside the rival's house in town.
OBJECTIVE: Find Prof. Oak
PLAN: 1) Read the sign at (11,5)
2) Head north
NEXT: GO 5 3
EXPECT: the sign names the building
RULED OUT: map 39 is Oak's lab
LEARNED: RED is my rival, he lives in this town | because: "RED is out at Grandpa's lab"
"""


def test_plan_reply_is_parsed_tolerantly():
    from pokemon_agent import planner
    p = planner.parse(GOOD_PLAN)
    assert p["check"].startswith("no:") and p["objective"] == "Find Prof. Oak" and p["next"] == "GO 5 3"
    assert p["plan"] == "1) Read the sign at (11,5)\n2) Head north" and p["ruled_out"] == ["map 39 is Oak's lab"]
    assert p["learned"][0].startswith("RED is my rival, he lives in this town | because:") and p["forget"] == []
    old = planner.parse("SITUATION: x\nPLAN: 1. y\nNEXT: z")  # an old three-part plan
    assert (old["situation"], old["next"], old["objective"], old["expect"]) == ("x", "z", "", "")
    assert planner.parse("just some text")["next"] == ""


def test_next_is_checked_like_a_picker_answer():
    from pokemon_agent import planner
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.screen_map import ScreenMap
    cells = {(x, y): "#" if y == 2 else "." for x in range(1, 11) for y in range(2, 11)} | {(4, 4): "#", (7, 6): "P"}
    obs = _overworld()  # a wall along the top screen row: nothing to explore upwards
    obs = obs.__class__(obs.ref, 0, "overworld", obs.nav, obs.screen, ScreenMap(5, 6, cells, {(7, 6): "girl, facing up"}))
    opts = legal_options(obs, SpatialMemory())
    assert planner.next_option("GO 5 3", opts, obs, None)[0] == Option("go", target=(5, 3))
    assert planner.next_option("TALK 7 6", opts, obs, None)[0].kind == "talk"
    near, _ = planner.next_option("GO 4 4", opts, obs, None)  # a wall: as close as the ground allows
    assert abs(near.target[0] - 4) + abs(near.target[1] - 4) == 1 and "it is blocked" in near.note
    assert planner.next_option("Find the lab", opts, obs, None) == (None, "")
    assert "not offered" in planner.next_option("EXPLORE up", opts, obs, None)[1]  # nothing unseen up there


def test_picker_sees_the_plans_current_move_as_an_answer():
    """Run 20261115-223426: the planner's NEXT was free text the picker had to translate, and the other plan steps
    were never handed over. Now the plan is a queue of moves, each shown as the option or answer that does it."""
    from pokemon_agent import planner
    from pokemon_agent.options import Option, legal_options
    from pokemon_agent.prompt import describe
    from pokemon_agent.state import note_result
    from pokemon_agent.options import Outcome
    st, obs = AgentState(), _overworld()
    reply = ("CHECK: no\nSITUATION: Outside the rival's house in town.\nOBJECTIVE: Find Prof. Oak\n"
             "PLAN:\n1. GO 5 3 to the corner\n2. EXPLORE up toward the town's north edge\n3. talk to whoever is there\n"
             "NEXT: GO 5 3\nEXPECT: the north edge")
    st.plan, st.plan_at, st.decisions = reply, 3, 5
    st.plan_parts = planner.parse(reply)
    st.plan_parts["moves"] = planner.moves(st.plan_parts)
    assert st.plan_parts["moves"] == ["GO 5 3", "EXPLORE up"]  # prose ("talk to whoever") is not a move
    opts = legal_options(obs, st.memory)
    st.plan_parts["now"] = planner.current_move(st, opts, obs, st.memory)
    text = describe(obs, st)
    assert "OBJECTIVE: Find Prof. Oak" in text and "SITUATION" not in text
    assert "Planner's next move (step 1 of 2): GO 5 3 = go to x 5, y 3: answer ANSWER: GO 5 3" in text
    note_result(st, Option("go", target=(5, 3)), Outcome("completed", "arrived", 3, (), steps=2), obs, 6)
    assert st.move_at == 1
    st.plan_parts["now"] = planner.current_move(st, opts, obs, st.memory)
    up = next(i for i, o in enumerate(opts, 1) if o.kind == "explore" and o.arg == "up")
    assert f"Planner's next move (step 2 of 2): EXPLORE up = explore up: answer ANSWER: {up}" in describe(obs, st)
    st.plan_parts["now"] = planner.current_move(st, [o for o in opts if o.kind != "explore"], obs, st.memory)
    assert "EXPLORE up is not possible here: explore up is not offered here" in describe(obs, st)
    st.move_at, st.plan_parts["now"] = 2, None
    assert "The planner's moves are all done" in describe(obs, st)
    assert "SITUATION: Outside" in describe(obs, st, role="plan")  # the planner reads its whole reply


def test_notes_and_ruled_out_are_kept_shown_and_forgotten():
    from pokemon_agent import planner
    from pokemon_agent.prompt import describe
    st = AgentState()
    st.heard = {"Hi BLUE! / RED is out at / Grandpa's lab.": 1}
    planner.apply_notes(st, planner.parse(GOOD_PLAN), 7, 0)
    planner.apply_notes(st, planner.parse(GOOD_PLAN + "LEARNED: Water beats fire\n"), 9, 0)  # repeats are not added
    assert [k["text"] for k in st.knowledge] == ["RED is my rival, he lives in this town", "Water beats fire"]
    assert [k["checked"] for k in st.knowledge] == [True, False]  # the quote spans a page break; no quote: a guess
    assert [r["text"] for r in st.ruled_out] == ["map 39 is Oak's lab"]
    plan_view, pick_view = describe(_overworld(), st, role="plan"), describe(_overworld(), st)
    assert "1. RED is my rival, he lives in this town (#7)" in plan_view
    assert "2. Water beats fire (#9; guess: no recorded text says this)" in plan_view
    assert "- RED is my rival, he lives in this town" in pick_view and "Water beats fire" not in pick_view
    for text in (plan_view, pick_view):
        assert "Already ruled out, do not retry:\n- map 39 is Oak's lab (#7)" in text
    planner.apply_notes(st, planner.parse("FORGET: 1"), 10, 0)
    assert [k["text"] for k in st.knowledge] == ["Water beats fire"]
    assert AgentState.from_dict(st.to_dict()).knowledge == st.knowledge


def test_replan_line_is_parsed_and_not_an_answer():
    from pokemon_agent.options import parse_choice, parse_replan
    reply = "The plan says GO 3 3 but that is a wall.\nANSWER: 4\nREPLAN: the target cell is a wall"
    assert parse_replan(reply) == "the target cell is a wall" and parse_choice(reply, 9) == 3
    assert parse_replan("ANSWER: 2") is None


def test_small_room_fully_seen_with_talked_marks_and_door_names_its_sign():
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.prompt import _map_line, describe
    from pokemon_agent.screen_map import ScreenMap
    st = AgentState()
    room = {(x, y): "#" if x in (0, 5) or y in (0, 5) else "." for x in range(6) for y in range(6)}
    st.memory.note_screen(39, ScreenMap(2, 2, room))
    st.people_seen[39], st.talked[39] = ["young woman", "red device on a table"], ["young woman"]
    line = _map_line(st, 39)
    assert "fully seen" in line and "young woman (talked), red device on a table: nobody and nothing else" in line
    town = SpatialMemory()
    town.note_screen(0, ScreenMap(13, 6, {(13, 6): ".", (14, 6): "."}))
    assert not town.map(0).fully_seen()
    cells = {(x, y): "." for x in range(9, 19) for y in range(2, 11)} | {(13, 5): "D", (11, 5): "S"}
    obs = _overworld()
    obs = obs.__class__(obs.ref, 0, "overworld", obs.nav.__class__("current", 0, 13, 6, "up", "none"), obs.screen,
                        ScreenMap(13, 6, cells))
    assert "(13,5) not used yet; sign at (11,5) not read yet: reading it tells you what this is" in describe(obs, st)
    st.sign_texts[0] = {"11,5": "RED's house"}
    assert '(13,5) not used yet; sign at (11,5) says "RED\'s house"' in describe(obs, st)


def test_old_checkpoint_state_loads_with_empty_new_fields():
    d = AgentState().to_dict()
    for k in ("plan_parts", "knowledge", "ruled_out", "story", "talked", "stall_mark", "entered_at", "people_seen"):
        d.pop(k)
    st = AgentState.from_dict(d)
    assert st.knowledge == [] and st.plan_parts == {} and st.story == [] and st.talked == {}


def test_unseen_ground_off_screen_is_offered_when_the_screen_shows_nothing_new():
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import Option, legal_options
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap

    # a corridor along y 2: the screen shows x -2..7, memory remembers it up to x 15; x 16 was never seen
    cells = {(x, y): "." if y == 2 and x >= 0 else "#" for x in range(-2, 8) for y in range(-2, 7)}
    mem = SpatialMemory()
    mem.map(0).seen.update({(x, y): "." if y == 2 else "#" for x in range(8, 16) for y in (1, 2, 3)})
    obs = Observation((0, 0), 0, "overworld", Nav("current", 0, 2, 2, "up", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(2, 2, cells))
    opts = legal_options(obs, mem)
    assert not [o for o in opts if o.kind == "explore"]  # the screen's edges show nothing new
    far = [o for o in opts if o.kind == "go" and o.target]
    assert [o.target for o in far] == [(15, 2)] and "unseen ground right" in far[0].label
    mem.map(0).seen[(16, 2)] = "#"  # now everything is known: nothing to offer
    assert not [o for o in legal_options(obs, mem) if o.kind == "go" and o.target]


def test_a_failed_expectation_is_ruled_out_when_the_planner_does_not_say_so():
    from pokemon_agent import planner
    st = AgentState()
    st.plan_parts = {"expect": "Oak appears in the lab when the middle ball is talked to"}
    planner.apply_notes(st, planner.parse("CHECK: no: Oak is not in the lab\nNEXT: EXPLORE up"), 12, 40)
    assert st.ruled_out == [{"text": 'expected "Oak appears in the lab when the middle ball is talked to": '
                                     "it did not happen", "at": 12}]
    planner.apply_notes(st, planner.parse("CHECK: yes: it worked"), 13, 40)
    assert len(st.ruled_out) == 1


def test_only_the_first_wild_win_is_milestone_evidence():
    from pokemon_agent.environment import Observation
    from pokemon_agent.options import Option, Outcome
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.state import note_changes, note_result
    st, pending = AgentState(), {}
    fight = Observation((0, 0), 0, "menu", Nav("current", 12, 5, 3, "up", "wild"), None)
    walk = Observation((0, 0), 0, "overworld", Nav("current", 12, 5, 3, "up", "none"), None)
    for n in (10, 20):
        note_changes(st, fight, n, 1, 1, pending)
        note_result(st, Option("advance"), Outcome("completed", "page_advanced", 1, (), pages=(
            "Wild RATTATA / appeared!", "SQUIRTLE gained / 20 EXP. Points!")), fight, n)
        note_changes(st, walk, n + 1, 1, 1, pending)
    assert len(st.battles) == 2 and [e["text"] for e in st.evidence] == ["wild battle won"]


def test_an_amount_box_offers_up_down_and_confirm():
    from pokemon_agent.environment import Observation
    from pokemon_agent.options import legal_options
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import Box, Line, ScreenRead
    items = Box(2, 4, 12, 19, "", (Line(4, " POKé BALL", False), Line(5, "        ¥200", False)), cursor_row=None,
                inactive_cursor_row=4, prompt=False, inline_cursor=False)
    amount = Box(9, 7, 11, 19, "", (Line(10, " ×01      ¥200", False),), cursor_row=None, inactive_cursor_row=None,
                 prompt=False, inline_cursor=False)
    obs = Observation((0, 0), 0, "menu", Nav("current", 42, 3, 4, "up", "none"), ScreenRead((items, amount), ()))
    labels = [o.label for o in legal_options(obs)]
    assert "press up (more)" in labels and "press down (fewer)" in labels and "press a (confirm the amount)" in labels
    assert "set the amount to 1 and confirm (up/down, then A)" not in labels  # money unknown
    rich = Observation((0, 0), 0, "menu", obs.nav, obs.screen, money=1100)
    assert [o.label for o in legal_options(rich) if o.kind == "amount"] == [
        "set the amount to 1 and confirm (up/down, then A) (¥200 of your ¥1100)", "set the amount to 2 and confirm "
        "(up/down, then A) (¥400 of your ¥1100)", "set the amount to 3 and confirm (up/down, then A) (¥600 of your ¥1100)",
        "set the amount to 5 and confirm (up/down, then A) (¥1000 of your ¥1100)"]
    plain = Observation((0, 0), 0, "menu", obs.nav, ScreenRead((items,), ()))
    assert not [o for o in legal_options(plain) if o.arg == "up"]


def test_a_remembered_way_off_the_map_is_a_fact_and_an_option():
    """Run 20261115-223426: after the lab the agent tried every wall along Pallet's north edge except the gap at
    x 10-11 it had walked through before; the gap was off screen and nothing pointed to it."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.prompt import describe
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap
    st = AgentState()
    st.memory.map(0).seen.update({(x, y): "#" if y == 0 else "." for x in range(0, 20) for y in (-1, 0, 1)})
    st.memory.map(0).seen.update({(10, 0): ".", (11, 0): "."})  # the gap in the trees; the rest of row -1 is cut off
    st.memory.map(0).visited.add((5, 1))
    cells = {(x, y): "." for x in range(-1, 9) for y in range(2, 11)}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 0, 3, 6, "up", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(3, 6, cells))
    ways = [o for o in legal_options(obs, st.memory) if o.kind == "go" and o.target == (10, -1)]
    assert ways and "the way off this map to the north" in ways[0].label
    assert "the map continues north at x 10, 11" in describe(obs, st, role="plan")


def test_fixes_from_run_225724():
    """Run 20261115-225724: an old walking move was shown in battle menus; EXIT 39 9 was "too far" though the path
    was remembered, and was named while on another map; "Got away safely!" counted as receiving something."""
    from pokemon_agent import planner
    from pokemon_agent.environment import Observation
    from pokemon_agent.options import Outcome, Option, resolve
    from pokemon_agent.prompt import describe
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap
    from pokemon_agent.state import note_result
    st = AgentState()
    st.plan, st.plan_at = "OBJECTIVE: north\nNEXT: EXPLORE up", 1
    st.plan_parts = planner.parse(st.plan) | {"moves": ["EXPLORE up"]}
    battle = Observation((0, 0), 0, "menu", Nav("current", 12, 10, 32, "up", "wild"), decode(bytes([0x7F] * 360)))
    assert "Planner's next move" not in describe(battle, st) and "NEXT:" not in describe(battle, st)
    # a long walk along remembered ground is fine; without a remembered path it is still refused
    mem = st.memory
    mem.map(33).seen.update({(x, 9): "." for x in range(10, 40)})
    cells = {(x, y): "." if y == 9 else "#" for x in range(6, 16) for y in range(5, 14)}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 33, 10, 9, "right", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(10, 9, cells))
    opts = legal_options(obs, mem)
    assert resolve("ANSWER: GO 39 9", opts, obs, mem)[0] == Option("go", target=(39, 9))
    assert "too far" in resolve("ANSWER: GO 10 40", opts, obs, mem)[1]
    mem.map(33).warps[(39, 9, "right")] = (1, 0, 17)
    viridian = Observation((0, 0), 0, "overworld", Nav("current", 1, 5, 17, "up", "none"), obs.screen,
                           ScreenMap(5, 17, {(x, y): "." for x in range(1, 11) for y in range(13, 22)}))
    why = planner.next_option("EXIT 39 9", legal_options(viridian, mem), viridian, mem)[1]
    assert why == "the known exit at x 39, y 9 is on map 33, and you are on map 1"
    note_result(st, Option("advance"), Outcome("completed", "dialogue_closed", 1, (), pages=("Got away safely!",)),
                obs, 266)
    note_result(st, Option("advance"), Outcome("completed", "page_advanced", 1, (), pages=("BLUE got / POTION!",)),
                obs, 267)
    assert [e["text"] for e in st.evidence] == ['read "BLUE got / POTION!"']


def test_walking_off_an_edge_with_go():
    """RUN001: 13 invalid replies were "GO 11 1" while standing on (11,1) at the town's north gap, "GO 10 -1" and
    "GO -1 16"; negative numbers did not parse and standing on the exit cell was refused."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import Option, parse_go, resolve
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap
    assert parse_go("ANSWER: GO 10 -1") == (10, -1) and parse_go("ANSWER: GO -1 16") == (-1, 16)
    mem = SpatialMemory()
    town = mem.map(0)
    town.seen.update({(x, y): "#" if y == 0 else "." for x in range(5, 15) for y in (-1, 0, 1, 2)})
    town.seen.update({(10, 0): ".", (11, 0): "."})
    town.visited.update({(11, 1), (11, 0)})
    cells = {(x, y): town.seen.get((x, y), ".") for x in range(6, 16) for y in range(-3, 6)}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 0, 11, 0, "up", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(11, 0, cells))
    opts = legal_options(obs, mem)
    assert resolve("ANSWER: GO 11 0", opts, obs, mem)[0] == Option("step", "up")  # on the edge: step through it
    assert resolve("ANSWER: GO 10 -1", opts, obs, mem)[0] == Option("go", target=(10, -1))


def test_talk_to_a_remembered_sign_off_screen_walks_next_to_it():
    """Test run 004058: 5 invalid replies were GO/TALK 13 13, Oak's lab sign, while it was off screen."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import resolve
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap
    mem = SpatialMemory()
    mem.map(0).seen.update({(x, y): "." for x in range(5, 16) for y in range(5, 15)} | {(13, 13): "S"})
    cells = {(x, y): "." for x in range(6, 16) for y in range(2, 11)}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 0, 11, 6, "down", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(11, 6, cells))
    opts = legal_options(obs, mem)
    for answer in ("ANSWER: TALK 13 13", "ANSWER: GO 13 13"):
        opt, why = resolve(answer, opts, obs, mem)
        assert opt.kind == "go" and abs(opt.target[0] - 13) + abs(opt.target[1] - 13) == 1 and "off screen" in opt.note


def test_go_past_a_known_edge_leaves_the_map_that_way():
    """RUN003: GO 11 36 / 20 34 / 23 35 past Viridian's bottom edge (y 35) were refused as too far."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import Option, resolve
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap
    mem = SpatialMemory()
    city = mem.map(1)
    city.seen.update({(x, y): "." if x in (20, 21) or y < 34 else "#" for x in range(10, 30) for y in range(20, 37)})
    city.visited.update({(21, 30), (21, 35)})
    city.set_limit("down", 35)
    cells = {(x, y): city.seen.get((x, y), "#") for x in range(17, 27) for y in range(26, 35)}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 1, 21, 30, "down", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(21, 30, cells))
    opts = legal_options(obs, mem)
    for target in ("ANSWER: GO 11 38", "ANSWER: GO 23 36"):
        opt, _ = resolve(target, opts, obs, mem)
        assert opt.kind == "go" and opt.target[1] == 36 and opt.target[0] in (20, 21)


def test_people_off_screen_are_shown_where_they_were_last_seen():
    """RUN005 (20261116-084620): back in the lab with the parcel, the screen showed only the aides near the door
    (Oak stands at the top of the room); the picker said "Professor Oak is not here" and left, five times."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.prompt import describe, maps_summary
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen_map import ScreenMap
    from pokemon_agent.state import note_screen

    st = AgentState()
    top = ScreenMap(5, 4, {(5, 4): "."}, {(5, 2): "PROF.OAK (old man in lab coat), facing down"})
    note_screen(st, Observation((0, 0), 0, "overworld", Nav("current", 40, 5, 4, "up", "none"), None, top), 120)
    door = ScreenMap(5, 11, {(x, y): "." for x in range(1, 11) for y in range(7, 16)}, {(2, 10): "scientist, facing up"})
    obs = Observation((0, 0), 0, "overworld", Nav("current", 40, 5, 11, "up", "none"), None, door)
    note_screen(st, obs, 454)
    st.memory.map(40).arrivals = 2
    text = describe(obs, st)
    assert ("Seen on this map before but not on screen now (walk toward where they were to look): "
            "PROF.OAK (old man in lab coat) (last seen at (5,2), #120)") in text
    assert "scientist (last seen at (2,10), #454)" in maps_summary(st)
    assert st.last_seen == AgentState.from_dict(st.to_dict()).last_seen


def test_the_plans_move_is_never_withheld_as_a_repeat():
    """RUN005: with the parcel in the bag, "take known exit ... (leads to map 40)" was withheld as picked twice
    without getting anywhere new, while the planner's move was that exit."""
    from collections import Counter

    from pokemon_agent.agent import offered
    from pokemon_agent.options import REPEAT_LIMIT, pick_key

    lab, step = Option("warp", target=(12, 11, "up", 40)), Option("step", "left")
    st = AgentState()
    obs = Observation((0, 0), 0, "overworld", Nav("current", 0, 12, 12, "up", "none"), None, None)
    spot = ("overworld", 0, 12, 12)
    picks = Counter({pick_key(spot, lab): REPEAT_LIMIT, pick_key(spot, step): REPEAT_LIMIT})
    assert offered([lab, step], picks, spot, st, obs) == [lab, step]  # everything withheld: offer all
    picks[pick_key(spot, step)] = 0
    assert offered([lab, step], picks, spot, st, obs) == [step]
    st.plan_parts, st.move_at = {"moves": ["EXIT 12 11"]}, 0
    assert offered([lab, step], picks, spot, st, obs) == [lab, step]


def test_the_exit_straight_back_is_not_offered_just_after_arriving():
    """RUN011 (20261119-133749, #657-#671): on entering Route 2 the picker took the exit back to Viridian at once,
    ~20 times ("I need to return to Viridian City to continue toward Route 2")."""
    from collections import Counter

    from pokemon_agent.agent import RETURN_GRACE, offered

    back, other = Option("warp", target=(7, 71, "down", 1)), Option("explore", "up")
    st = AgentState()
    st.arrived, st.decisions = [13, 1, 657, 7, 71], 657
    obs = Observation((0, 0), 0, "overworld", Nav("current", 13, 7, 71, "up", "none"), None, None)
    spot = ("overworld", 13, 7, 71)
    assert offered([back, other], Counter(), spot, st, obs) == [other]
    st.decisions = 657 + RETURN_GRACE
    assert offered([back, other], Counter(), spot, st, obs) == [back, other]
    st.decisions = 657
    st.plan_parts, st.move_at = {"moves": ["EXIT 7 71"]}, 0  # the planner's own move stays offered
    assert back in offered([back, other], Counter(), spot, st, obs)


def test_battle_pages_are_not_what_was_heard_on_a_map():
    """RUN006: Route 1's "heard here" was six battle pages ("Wild PIDGEY / appeared!", "Go! BULBASAUR!", ...)."""
    from pokemon_agent.state import end_talk

    st = AgentState()
    for pages in (["Wild PIDGEY", "appeared!"], ["BULBASAUR", "used TACKLE!"], ["ROUTE 1", "PALLET TOWN -"]):
        st.talk = pages
        end_talk(st, 5, 12)
    assert st.heard_on[12] == ["ROUTE 1 / PALLET TOWN -"]


def test_people_on_screen_say_whether_they_were_talked_to():
    """RUN007 session 2 (20261116-145242, #2028): in the gym, the picker stood one step below the leader, listed only
    as "boy with glasses", and left: nothing said this was someone it had never spoken to."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.prompt import describe
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen_map import ScreenMap

    st = AgentState()
    st.talked[54] = ["man in cap"]
    smap = ScreenMap(4, 2, {(x, y): "." for x in range(-1, 10) for y in range(-2, 7)}, {(4, 1): "boy with glasses, facing down", (7, 4): "man in cap, facing left"})
    text = describe(Observation((0, 0), 0, "overworld", Nav("current", 54, 4, 2, "up", "none"), None, smap), st)
    assert ("People and objects on screen: (4,1) boy with glasses, facing down (not talked to yet); "
            "(7,4) man in cap, facing left (talked to here before)") in text


def test_routes_to_an_offscreen_goal_never_step_on_a_door():
    """RUN007 session 2: "go to x 19, y 5" from (16,18) walked into the gym door at (16,17) five times."""
    from pokemon_agent.memory import SpatialMemory
    mem = SpatialMemory()
    cells = {(x, y): "." for x in range(10, 20) for y in (18, 19)} | {(x, 17): "#" for x in range(10, 20)}
    cells[(16, 17)] = "D"
    assert mem.route(2, (16, 18), (19, 5), cells) is None  # behind the wall: not through the door
    assert mem.route(2, (16, 18), (16, 17), cells) == ["up"]  # the door itself is still a goal
    cells[(17, 18)], cells[(17, 19)] = "D", "."
    assert mem.route(2, (16, 18), (18, 18), cells) == ["down", "right", "right", "up"]


def test_a_fainted_party_is_one_story_line():
    """RUN008: "the whole party fainted" was written at #177, #178 and #179, each one counted as progress."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.rom_profile import Nav, PartyMon
    from pokemon_agent.state import note_changes
    st = AgentState()
    out = (PartyMon("SQUIRTLE", 5, 0, 19, "FNT", ()),)
    for n in (177, 178, 179):
        note_changes(st, Observation((0, 0), 0, "dialogue", Nav("current", 40, 4, 6, "up", "trainer"), None,
                                     party=out), n, 1, 1, {})
    assert st.story == ["#177 the whole party fainted"] and st.progress == 1
    st = AgentState()  # RUN008 #115: the starter's data is not written yet (level 0, HP 0)
    note_changes(st, Observation((0, 0), 0, "dialogue", Nav("current", 40, 7, 4, "up", "none"), None,
                                 party=(PartyMon("SQUIRTLE", 0, 0, 0, "OK", ()),)), 115, 1, 0, {})
    assert not any("fainted" in s for s in st.story)


def test_talking_to_something_whose_way_round_is_off_screen_still_picks_a_cell_next_to_it():
    """RUN008 session 7 (#1272): in Viridian Forest, the sign at (2,1) beside the north exit (2,0) was reached by
    column x 2, which joins the player's column only off screen; the talk skill gave up at once."""
    from pokemon_agent.navigation import _talk_spot
    from pokemon_agent.screen_map import ScreenMap

    cells = {(x, y): "#" for x in range(2, 12) for y in range(-3, 6)}
    cells |= {(x, y): "." for x in range(6, 12) for y in range(1, 6)} | {(2, y): "." for y in range(2, 6)}
    cells[(2, 0)], cells[(2, 1)] = "D", "S"
    from pokemon_agent.memory import SpatialMemory
    mem = SpatialMemory()
    reach = lambda c: mem.route(51, (6, 1), c, cells)  # noqa: E731 (the way round runs below the screen)
    assert _talk_spot(ScreenMap(6, 1, cells), (2, 1), (6, 1), reach) == ((2, 2), "up")
    for y in range(6, 12):
        mem.map(51).seen.update({(x, y): "#" for x in range(0, 12)})  # seen since: closed below
    assert _talk_spot(ScreenMap(6, 1, cells), (2, 1), (6, 1), reach) is None


def test_an_unreached_offscreen_target_is_not_offered_again():
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap

    cells = {(x, y): "." for x in range(-2, 8) for y in range(-2, 7)}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 51, 2, 2, "up", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(2, 2, cells))
    mem = SpatialMemory()
    mem.map(51).seen.update({(x, 7): "." for x in range(-2, 8)})  # ground below the screen, its far side unseen
    offered = [o.target for o in legal_options(obs, mem) if o.kind == "go" and o.target]
    assert offered
    for t in offered:
        mem.map(51).unreached[t] = 2
    assert not [o for o in legal_options(obs, mem) if o.kind == "go" and o.target in offered]


def test_go_to_a_cell_with_no_way_found_twice_is_refused_with_the_reason():
    """RUN008 session 9 (#1667-1670): "GO 12 9" on Route 2 ended no_way_closer_found four times in a row."""
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import resolve
    obs, mem = _overworld(map_id=13), SpatialMemory()
    opts = legal_options(obs, mem)
    assert resolve("ANSWER: GO 7 6", opts, obs, mem)[0] == Option("go", target=(7, 6))
    mem.map(13).unreached[(7, 6)] = 2
    option, why = resolve("ANSWER: GO 7 6", opts, obs, mem)
    assert option is None and "No way to x 7, y 6 was found" in why


def test_targets_with_no_way_found_are_listed_for_the_planner():
    from pokemon_agent.prompt import maps_summary
    st = AgentState()
    st.memory.map(1).visited.add((30, 10))
    st.memory.map(1).unreached[(32, 7)] = 2
    assert "no way found to (walking there failed twice since you arrived): (32,7)" in maps_summary(st)


def test_indoors_the_screen_section_says_where_the_place_goes_on_unseen():
    """Owner, after RUN008: in buildings the agent talked to whoever was visible from the door and left (Brock stands
    at the top of his gym, never on screen from the door)."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.prompt import describe
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen_map import ScreenMap

    st = AgentState()
    st.places[54] = "PEWTER CITY (indoors: a building, cave or other inside area)"
    cells = {(x, y): "." for x in range(0, 10) for y in range(9, 14)} | {(x, y): "#" for x in range(0, 10) for y in (14, 15, 16, 17)}
    smap = ScreenMap(4, 13, cells)
    obs = Observation((0, 0), 0, "overworld", Nav("current", 54, 4, 13, "up", "none"), None, smap)
    st.memory.note_screen(54, smap)
    text = describe(obs, st)
    assert "This place goes on beyond what you have seen (" in text and "up: x 0-7, y 9-13" in text
    st.places[54] = "PEWTER CITY (outdoors)"
    assert "goes on beyond" not in describe(obs, st)


def test_getting_an_item_triggers_a_plan_that_quotes_what_was_said():
    """RUN009 (#292-#339): OAK's PARCEL in the bag and the clerk's "Will you take it to him?" heard, yet the plan
    kept looking for Viridian's gym; nothing about the new item made the planner look again."""
    from pokemon_agent import planner
    from pokemon_agent.environment import Observation
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.state import note_changes
    st, pending = AgentState(), {}
    st.plan, st.plan_at, st.bag_seen = "OBJECTIVE: find the gym", 280, []
    st.talk = ["You know PROF. / OAK, right?", "His order came in. / Will you take it / to him?", "BLUE got / OAK's PARCEL!"]
    obs = Observation((0, 0), 0, "dialogue", Nav("current", 42, 3, 5, "up", "none"), None, bag=(("OAK's PARCEL", 1),))
    note_changes(st, obs, 292, None, None, pending)
    assert pending["item"].startswith("you just got OAK's PARCEL (the game said: \"You know PROF. / OAK, right? / His")
    assert planner.reason_to_plan(st, 293, pending) is None  # the conversation is still open
    st.talk, st.last_talk = [], {"to": 293, "times": 1}
    assert planner.reason_to_plan(st, 293 + planner.TALK_SETTLE, pending) == pending["item"]


def test_a_routine_wild_battle_does_not_replan_but_low_hp_does():
    """RUN009 segment 3: a replan after every wild battle dropped the move the battle interrupted ("go to x 1, y 14",
    the way to Viridian Forest's exit), so the forest took 152 decisions."""
    from pokemon_agent.environment import Observation
    from pokemon_agent.rom_profile import Nav, PartyMon
    from pokemon_agent.options import Option, Outcome
    from pokemon_agent.state import note_changes, note_result

    def battle_then(hp):
        st, pending = AgentState(), {}
        mon = (PartyMon("SQUIRTLE", 12, hp, 37, "OK", (("BUBBLE", 20),)),)
        fight = Observation((0, 0), 0, "battle", Nav("current", 51, 2, 20, "up", "wild"), None, party=mon)
        note_changes(st, fight, 10, 1, 1, pending)
        note_result(st, Option("advance"), Outcome("completed", "page_advanced", 1, (), pages=(
            "Wild METAPOD / appeared!", "Enemy METAPOD / fainted!", "SQUIRTLE gained / 40 EXP. Points!")), fight, 12)
        note_changes(st, Observation((0, 0), 0, "overworld", Nav("current", 51, 2, 20, "up", "none"), None,
                                     party=mon), 20, 1, 1, pending)
        return st, pending
    st, pending = battle_then(30)
    assert "battle" not in pending and len(st.battles) == 1  # recorded, no plan
    assert "battle" in battle_then(10)[1]  # 10/37 HP: the planner looks again (heal?)


def test_a_poisoned_pokemon_says_it_loses_hp_as_you_walk():
    from pokemon_agent.rom_profile import PartyMon
    assert "PSN (poisoned: it loses HP as you walk" in PartyMon("SQUIRTLE", 13, 10, 37, "PSN", ()).line()
    assert PartyMon("SQUIRTLE", 13, 10, 37, "OK", ()).line() == "SQUIRTLE L13 HP 10/37 OK; moves: "


def test_low_hp_or_no_pp_says_what_can_fix_it():
    from pokemon_agent.environment import Observation
    from pokemon_agent.prompt import describe
    from pokemon_agent.rom_profile import Nav, PartyMon
    st = AgentState()
    st.places[41] = "VIRIDIAN CITY (indoors: a building)"
    st.people_seen[41] = ["trainer (man)", "nurse"]
    nav = Nav("current", 51, 5, 5, "up", "none")
    ok = Observation((0, 0), 0, "battle", nav, None, party=(PartyMon("SQUIRTLE", 13, 30, 37, "OK", (("BUBBLE", 9),)),))
    assert "Needs care" not in describe(ok, st)
    low = Observation((0, 0), 0, "battle", nav, None, bag=(("POTION", 1), ("POKé BALL", 2)),
                      party=(PartyMon("SQUIRTLE", 13, 4, 37, "OK", (("TACKLE", 1), ("BUBBLE", 0))),))
    assert ("Needs care: SQUIRTLE 4/37 HP; BUBBLE 0 PP. Pokémon Centers you have been in (the nurse heals the whole "
            "party, HP and PP): VIRIDIAN CITY (map 41); in your bag: POTION x1 (START, ITEM).") in describe(low, st)
    st.places[15] = "ROUTE 4 (outdoors)"
    st.memory.map(15).labels[(11, 5)] = "POKé"  # seen, not entered (D-110)
    assert ('Pokémon Center doors seen ("POKé" painted by the door): ROUTE 4 (map 15) door (11,5); in your bag'
            in describe(low, st))
    # nearest first, in map changes the agent has made; a blackout's jump is no way (RUN011 session 13: at 3/78 in
    # Mt. Moon the planner set out for Viridian, 7 map changes away, past ROUTE 4's Center, 3 away)
    st.places[1] = "VIRIDIAN CITY (outdoors)"
    st.memory.map(1).labels[(23, 25)] = "POKé"
    st.visits = [[1, 10], [13, 20], [2, 30], [15, 40], [59, 50], [41, 75], [1, 80]]
    st.story = ["#70 the whole party fainted"]
    text = describe(Observation((0, 0), 0, "battle", Nav("current", 59, 5, 5, "up", "none"), None,
                                party=(PartyMon("SQUIRTLE", 13, 0, 37, "OK", ()),)), st)
    assert ("Needs care: SQUIRTLE fainted. " in text and "SQUIRTLE L13 HP 0/37 FAINTED" in text
            and "ROUTE 4 (map 15) door (11,5), 1 map changes away, VIRIDIAN CITY (map 1) door (23,25), 4 map changes"
            in text)
    assert "is nearer" not in text  # no goal names a Center yet
    st.goals = [{"text": "Heal the party at the Viridian City Pokémon Center", "status": "active", "since": 80,
                 "note": "", "level": 0}]
    text = describe(Observation((0, 0), 0, "battle", Nav("current", 59, 5, 5, "up", "none"), None,
                                party=(PartyMon("SQUIRTLE", 13, 0, 37, "OK", ()),)), st)
    assert ('your goal "Heal the party at the Viridian City Pokémon Center" names VIRIDIAN CITY\'s Center, about 2 map '
            "changes away; ROUTE 4 (map 15) door (11,5) is nearer, about 2" not in text)  # a tie is not nearer
    st.visits = [[1, 10], [13, 20], [2, 30], [15, 40], [59, 50], [41, 75], [1, 80], [13, 85], [2, 90], [59, 95]]
    text = describe(Observation((0, 0), 0, "battle", Nav("current", 59, 5, 5, "up", "none"), None,
                                party=(PartyMon("SQUIRTLE", 13, 0, 37, "OK", ()),)), st)
    assert "names VIRIDIAN CITY's Center" in text and "ROUTE 4 (map 15) door (11,5) is nearer" in text


def test_a_talk_target_that_could_not_be_reached_twice_is_not_offered():
    from pokemon_agent.environment import Observation
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import resolve
    from pokemon_agent.rom_profile import Nav
    from pokemon_agent.screen import decode
    from pokemon_agent.screen_map import ScreenMap
    cells = {(x, y): "." for x in range(-2, 8) for y in range(-2, 7)} | {(5, 1): "P"}
    obs = Observation((0, 0), 0, "overworld", Nav("current", 51, 2, 2, "up", "none"), decode(bytes([0x10] * 360)),
                      ScreenMap(2, 2, cells, {(5, 1): "item ball (Poké Ball), facing down"}))
    mem = SpatialMemory()
    assert any(o.kind == "talk" for o in legal_options(obs, mem))
    mem.map(51).unreached[(5, 1)] = 2
    opts = legal_options(obs, mem)
    assert not any(o.kind == "talk" for o in opts)
    assert "could not be reached" in resolve("ANSWER: TALK 5 1", opts, obs, mem)[1]


def test_the_picker_sees_only_the_newest_ruled_out_guesses():
    from pokemon_agent.prompt import RULED_OUT_PICKER, _ruled_out, _ruled_out_short
    st = AgentState()
    st.ruled_out = [{"text": f"guess {i}", "at": i} for i in range(8)]
    short = _ruled_out_short(None, st, [])
    assert short.count("\n- ") == RULED_OUT_PICKER and "guess 7" in short and "guess 4" not in short
    assert short.endswith("(and 5 earlier)") and _ruled_out(None, st, []).count("\n- ") == 8


def test_hollow_cursor_menus_offer_buttons_not_selects():
    """RUN011 2026-11-20: the Mart's "Thank you!" under BUY/SELL/QUIT with only ▷; "select QUIT" never worked."""
    from pokemon_agent.screen import Box, Line, ScreenRead
    menu = Box(0, 0, 6, 10, "", (Line(1, " BUY", False), Line(3, " SELL", False), Line(5, " QUIT", False)), None, 5, False, False)
    text = Box(12, 0, 17, 19, "", (Line(14, "Thank you!", False),), None, None, False, False)
    obs = Observation((0, 0), 0, "choice", Nav("current"), ScreenRead((menu, text), (), ()))
    assert [o.label for o in legal_options(obs)] == ["press a", "press b", "wait"]


def test_a_refused_plan_move_is_ruled_out_for_the_planner():
    from pokemon_agent import planner
    state = AgentState()
    why = "No way to x 12, y 29 was found the last 2 times you tried (the ground between is blocked)."
    planner.note_refused(state, "GO 12 29", why, 5)
    planner.note_refused(state, "GO 12 29", why, 9)  # once only
    assert [r["text"] for r in state.ruled_out] == [
        "GO 12 29: refused, No way to x 12, y 29 was found the last 2 times you tried (the ground between is blocked)."]


def test_a_walk_a_wild_battle_cut_short_is_carried_on_after_it():
    """RUN011 session 6: three "GO 1 14" (115 steps through Viridian Forest's grass) each stopped at a wild battle;
    the triggers built up during the walk replanned and the picker went elsewhere every time (D-109)."""
    from pokemon_agent.agent import RESUME_TIMES, resumed_walk, walk_cut_short
    from pokemon_agent.options import Outcome
    st = AgentState()
    go = Option("go", target=(1, 14))
    battle, here = _overworld(16, 40, 51), Observation((0, 0), 0, "battle", Nav("current", 51, 16, 38, "up", "wild"),
                                                     decode(bytes([0x10] * 360)))
    st.resume = walk_cut_short(st, go, Outcome("interrupted", "battle_started", 9, (), steps=2), here, 100)
    assert st.resume == [51, "go", "", 1, 14, 100, 1]
    st.resume = walk_cut_short(st, Option("fight", "BUBBLE"), Outcome("completed", "page_advanced", 1, ()), here, 101)
    assert st.resume is not None  # the battle's own decisions keep it
    assert resumed_walk(st, [], battle, 110, {}).key == go.key  # back in the overworld: the same walk, no model call
    assert resumed_walk(st, [], battle, 110, {"battle": "a battle just ended: lost"}) is None  # the planner first
    assert resumed_walk(st, [], _overworld(16, 40, 12), 110, {}) is None  # another map (a blackout, a warp)
    assert resumed_walk(st, [], battle, 150, {}) is None  # too long ago
    st.resume = walk_cut_short(st, Option("step", "up"), Outcome("completed", "moved", 1, (), steps=1), battle, 111)
    assert st.resume is None  # the picker or planner chose something else in the overworld
    for n in range(RESUME_TIMES + 1):  # a 4th battle on the same walk leaves the choice to the models
        st.resume = walk_cut_short(st, go, Outcome("interrupted", "battle_started", 9, ()), here, 120 + n)
    assert st.resume is None
    st.resume = [51, "go", "", 1, 14, 100, 1]
    assert AgentState.from_dict(st.to_dict()).resume == st.resume  # kept in checkpoints


def test_the_last_center_that_healed_is_where_a_blackout_returns():
    """RUN011 sessions 9 and 11: two blackouts woke the party in Viridian, ~180 decisions back each (D-111)."""
    from pokemon_agent.options import Outcome
    from pokemon_agent.prompt import describe
    from pokemon_agent.rom_profile import PartyMon
    from pokemon_agent.state import note_result
    st = AgentState()
    st.places[58] = "PEWTER CITY (indoors: a building)"
    inside = Observation((0, 0), 0, "dialogue", Nav("current", 58, 3, 3, "up", "none"), None,
                         party=(PartyMon("WARTORTLE", 20, 70, 70, "OK", (("BUBBLE", 30),)),))
    assert "you wake at" not in describe(inside, st)
    note_result(st, Option("advance"), Outcome("completed", "page_advanced", 1, (), pages=(
        "Thank you! / Your POKéMON are / fighting fit!",)), inside, 7)
    assert st.last_center == 58
    assert "you wake at the last Pokémon Center whose nurse healed you: PEWTER CITY (map 58)" in describe(inside, st)
    old = st.to_dict() | {"last_center": None, "heard_on": {"41": ["Welcome ... / fighting fit! / We hope"],
                                                            "58": ["Welcome ... / fighting fit!"]},
                          "entered_at": {"41": 5, "58": 90}}
    assert AgentState.from_dict(old).last_center == 58  # older checkpoints: the latest-entered such map


def test_a_checkpoint_forgets_an_exit_a_blackout_made():
    st = AgentState()
    st.visits = [[59, 10], [61, 20], [1, 46], [41, 48]]
    st.story = ["#45 the whole party fainted"]
    st.memory.map(61).warps[(14, 32, "left")] = (1, 23, 26)
    st.memory.map(61).warps[(5, 5, "up")] = (59, 2, 2)
    st.memory.map(1).warps[(23, 26, "up")] = (41, 3, 7)
    back = AgentState.from_dict(st.to_dict())
    assert back.memory.map(61).warps == {(5, 5, "up"): (59, 2, 2)} and back.memory.map(1).warps


def test_a_conversation_going_round_after_the_same_answers_is_pointed_out():
    """RUN011 session 16: NO to "Delete an older move...?" and NO to "Abandon learning WITHDRAW?", 70 times (D-114)."""
    from types import SimpleNamespace as NS
    from pokemon_agent.prompt import _talk_now
    from pokemon_agent.state import note_result
    st = AgentState()
    obs = NS(nav=NS(in_battle="none", map_id=36), party=())
    for _ in range(3):
        st.talk += ["WARTORTLE is / trying to learn", "Delete an older / move to make room"]
        for _ in range(2):
            note_result(st, Option("select", "NO"), NS(pages=(), termination="completed", reason="option_confirmed",
                                                       steps=0, map_changes=0), obs, 5)
    text = _talk_now(None, st, [])
    assert "(you chose NO)" in text and 'going round: "' in text and "come back 3 times, after your answers NO, NO" in text
    st.talk = st.talk[:5]
    assert "going round" not in _talk_now(None, st, [])
