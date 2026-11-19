"""R07 (YES/NO) and R08 (naming keyboard). Run with `uv run pytest -q -m rom`."""

from pathlib import Path

import pytest

from pokemon_agent.controller import advance_one_page, select_visible_option
from pokemon_agent.environment import observe
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.rom_profile import read_party, read_party_count
from pokemon_agent.runner import Runner
from routes import LAB_TO_CHARMANDER, MOM_TO_GRASS, TO_MOM, advance_until_not_dialogue, run_cutscene, walk, wait_mode

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]


@pytest.fixture(scope="module")
def yes_no_state(tmp_path_factory):
    """Oak's 'So! You want the fire POKéMON, CHARMANDER?' with YES/NO not yet drawn."""
    path = tmp_path_factory.mktemp("st") / "starter_question.state"
    with Runner.open(ROM) as r:
        setup_newgame(r, path.with_name("newgame.state"))
        walk(r, TO_MOM + MOM_TO_GRASS)
        _, settled = run_cutscene(r)
        assert settled
        walk(r, LAB_TO_CHARMANDER)
        r.press("a", hold_frames=2, release_frames=1, epoch=r.epoch)
        for _ in range(4):  # dex page(s), fade back, then Oak's question
            wait_mode(r)
            advance_until_not_dialogue(r)
            if observe(r).mode == "choice":
                break
        assert observe(r).mode == "choice"
        r.save_state(path)
    return path


def test_r07_dialogue_helper_stops_at_yes_no(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        obs = observe(r)
        assert obs.mode == "choice" and obs.screen.menus[0].options == ("YES", "NO")
        frames = r.frame_count
        res = advance_one_page(r, epoch=r.epoch)  # must not confirm anything
        assert (res.termination, res.reason, res.inputs) == ("rejected", "precondition_mode_choice", ())
        assert r.frame_count == frames


def test_r07_no_is_confirmed_only_with_cursor_on_no(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        res = select_visible_option(r, "NO", epoch=r.epoch)
        assert (res.termination, res.reason, res.inputs) == ("completed", "option_confirmed", ("down", "a"))
        advance_until_not_dialogue(r)
        assert observe(r).mode == "overworld" and read_party_count(r) == 0


def test_r07_yes_takes_starter_then_stops_at_nickname_prompt(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        res = select_visible_option(r, "YES", epoch=r.epoch)
        assert (res.reason, res.inputs) == ("option_confirmed", ("a",))
        results = advance_until_not_dialogue(r)
        assert results[-1].reason == "choice_appeared" and results[-1].choice.options == ("YES", "NO")
        assert read_party_count(r) == 1


def test_select_rejects_label_not_visible(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        res = select_visible_option(r, "MAYBE", epoch=r.epoch)
        assert (res.termination, res.reason, res.inputs) == ("rejected", "label_not_visible", ())


def test_r08_naming_keyboard_is_naming_not_dialogue(yes_no_state):
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        select_visible_option(r, "YES", epoch=r.epoch)
        advance_until_not_dialogue(r)
        res = select_visible_option(r, "YES", epoch=r.epoch)  # yes, give a nickname
        assert res.reason == "option_confirmed"
        obs = wait_mode(r, leave=("dialogue", "choice", "transition", "unknown"))
        assert obs.mode == "naming"
        frames = r.frame_count
        assert advance_one_page(r, epoch=r.epoch).reason == "precondition_mode_naming"
        assert select_visible_option(r, "A", epoch=r.epoch).reason == "precondition_mode_naming"
        assert r.frame_count == frames


def test_starter_milestone_is_checked_by_code_and_claims_are_ignored(yes_no_state, tmp_path):
    """Scripted model picks YES at Oak's question, declines a nickname and writes MILESTONE lines (D-075: no longer
    read). Only code records milestones; the starter's checkpoint restores with the party of 1."""
    import json
    import re

    from pokemon_agent import checkpoint
    from pokemon_agent.agent import run_episode
    from pokemon_agent.state import AgentState
    from pokemon_agent.models import Models
    from pokemon_agent.runlog import RunLog

    class Claimer:
        def __init__(self):
            self.yes_no = 0

        def post(self, url, headers, body, timeout):
            prompt = body["messages"][1]["content"]
            want = "YES" if self.yes_no == 0 else "NO"
            m = re.search(rf"(\d+)\. select {want}", prompt)
            if m:
                self.yes_no += 1
            text = f"Taking it.\nANSWER: {m.group(1) if m else 1}\nMILESTONE: got my first Pokemon"
            return 200, {}, {"choices": [{"message": {"content": text}}], "usage": {}}

    cfg = {"budget": {"max_spend_usd": 0, "requests_per_minute": 0},
           "providers": {"p": {"base_url": "http://fake/v1", "api_key_env": ""}},
           "roles": {"choose": {"provider": "p", "model": "fake/m:free"}}}
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        state = AgentState()
        log = RunLog(tmp_path / "runs", {}, run_id="s")
        run_episode(r, Models(cfg, transport=Claimer(), sleep=lambda s: None), log, max_actions=12, state=state,
                    on_checkpoint=lambda tag: checkpoint.write(tmp_path / "ck", tag, r, state.to_dict(), {}))
    path = log.dir / "milestones.jsonl"
    every = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    assert all(x.get("source") == "code" for x in every)  # the MILESTONE lines were not recorded
    assert [x["id"] for x in every] == ["starter"]
    with Runner.open(ROM) as r:
        checkpoint.load(every[0]["checkpoint"], r)
        assert read_party_count(r) == 1
    assert '"party_count_changed"' in (log.dir / "events.jsonl").read_text()


def test_party_reader_after_taking_the_starter(yes_no_state):
    from pokemon_agent.rom_profile import read_party
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        assert read_party(r) == []
        select_visible_option(r, "YES", epoch=r.epoch)
        advance_until_not_dialogue(r)  # stops at "give a nickname?" YES/NO
        select_visible_option(r, "NO", epoch=r.epoch)
        advance_until_not_dialogue(r)
        (mon,) = read_party(r)
        assert (mon.name, mon.level, mon.status) == ("CHARMANDER", 5, "OK")
        assert mon.hp == mon.max_hp > 0
        assert [m for m, _ in mon.moves] == ["SCRATCH", "GROWL"] and all(pp > 0 for _, pp in mon.moves)
        assert mon.line().startswith("CHARMANDER L5 HP ")
        from pokemon_agent.rom_profile import item_name, read_bag, read_money
        assert read_bag(r) == [] and read_money(r) == 3000  # a new game starts with an empty bag and ¥3000
        assert (item_name(r, 4), item_name(r, 0x46), item_name(r, 0xC4), item_name(r, 0xCA)) == (
            "POKé BALL", "OAK's PARCEL", "HM01", "TM02")


def test_rival_battle_menu_fight_and_move_selection(yes_no_state, tmp_path):
    """M07: the battle menu is a 2x2 grid (FIGHT/PKMN/ITEM/RUN) and the move list has no box
    corners; both are menus the controller can select from; battle text is dialogue."""
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to

    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        select_visible_option(r, "YES", epoch=r.epoch)
        advance_until_not_dialogue(r)
        select_visible_option(r, "NO", epoch=r.epoch)
        for _ in range(200):  # rival picks, then walk toward the lab door until the rival battle menu
            o = observe(r)
            if o.nav.in_battle == "trainer" and o.mode == "menu":
                break
            if o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
            elif o.mode == "overworld" and o.nav.in_battle == "none":
                _walk_or_wait(r, _toward_lab_door(o))
            else:
                r.wait(20, epoch=r.epoch)
        o = observe(r)
        assert o.mode == "menu" and o.screen.menus[0].options == ("FIGHT", "PKMN", "ITEM", "RUN")
        assert o.screen.menus[0].selected == 0
        assert select_visible_option(r, "FIGHT", epoch=r.epoch).reason == "option_confirmed"
        for _ in range(30):  # the move list is drawn a few frames after FIGHT
            moves = observe(r).screen.menus
            if moves:
                break
            r.wait(2, epoch=r.epoch)
        assert moves and moves[-1].options == ("SCRATCH", "GROWL")
        assert select_visible_option(r, "GROWL", epoch=r.epoch).inputs == ("down", "a")
        res = advance_one_page(r, epoch=r.epoch)
        assert res.text_pages and "GROWL" in " ".join(res.text_pages[0].lines)


def test_rival_battle_to_the_end_with_scratch(yes_no_state):
    """Whole rival battle with FIGHT/SCRATCH: every text page (including the level-up stats page
    beside its panel, which has no prompt arrow) advances, and the game returns to the overworld."""
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to

    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        select_visible_option(r, "YES", epoch=r.epoch)
        advance_until_not_dialogue(r)
        select_visible_option(r, "NO", epoch=r.epoch)
        fought = False
        for _ in range(400):
            o = observe(r)
            if fought and o.nav.in_battle == "none" and o.mode == "overworld":
                break
            if o.mode == "menu":
                fought = True
                opts = o.screen.menus[-1].options
                select_visible_option(r, "FIGHT" if "FIGHT" in opts else "SCRATCH", epoch=r.epoch)
            elif o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
            elif o.mode == "overworld" and not fought:
                _walk_or_wait(r, _toward_lab_door(o))
            else:
                r.wait(10, epoch=r.epoch)
        assert fought and observe(r).nav.in_battle == "none" and observe(r).mode == "overworld"
        assert read_party(r)[0].level >= 6


def _toward_lab_door(o):
    """A scripted walk toward the lab's exit (the rival stops the player on the way): the door if on screen, else
    the lowest walkable cell in view (go_to plans its route first and refuses cells it cannot reach)."""
    doors = o.screen_map.doors()
    if doors:
        return doors[0]
    from pokemon_agent.memory import SpatialMemory
    here, mem = (o.nav.x, o.nav.y), SpatialMemory()
    ok = [c for c, ch in o.screen_map.cells.items() if ch == "." and c != here
          and mem.route(o.nav.map_id, here, c, o.screen_map.cells)]
    return max(ok, key=lambda c: (c[1], -abs(c[0] - o.nav.x))) if ok else (o.nav.x, o.nav.y + 1)


def _walk_or_wait(r, goal):
    """go_to plans first and refuses an unreachable cell without pressing anything (while the rival's script runs,
    the lab reads as walls): let the game run on then, as the agent's next action would."""
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to
    if not go_to(r, SpatialMemory(), goal).actions:
        r.wait(20, epoch=r.epoch)


def _toward_route_1(o):
    """Pallet Town's north exit (10,-1), in hops of at most 8 rows (go_to does not guess routes across far unseen
    ground)."""
    return (10, max(-1, o.nav.y - 8))


def _play_rival_battle(r):
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to

    select_visible_option(r, "YES", epoch=r.epoch)
    advance_until_not_dialogue(r)
    select_visible_option(r, "NO", epoch=r.epoch)
    fought = False
    for _ in range(400):
        o = observe(r)
        if fought and o.nav.in_battle == "none" and o.mode == "overworld":
            return
        if o.mode == "menu":
            fought = True
            opts = o.screen.menus[-1].options
            select_visible_option(r, "FIGHT" if "FIGHT" in opts else "SCRATCH", epoch=r.epoch)
        elif o.mode == "dialogue":
            advance_one_page(r, epoch=r.epoch)
        elif o.mode == "overworld" and not fought:
            _walk_or_wait(r, _toward_lab_door(o))
        else:
            r.wait(10, epoch=r.epoch)
    raise AssertionError("rival battle did not finish")


def test_r11_wild_battle_interrupts_navigation_and_route_resumes(yes_no_state):
    """R11: walking north through Route 1 grass, a wild battle interrupts go_to (battle_started);
    after RUN the same go_to call continues from where it stopped."""
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to

    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        _play_rival_battle(r)
        mem, interrupted = SpatialMemory(), None
        for _ in range(60):
            o = observe(r)
            if o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
                continue
            if o.mode != "overworld":
                r.wait(10, epoch=r.epoch)
                continue
            n = o.nav
            if n.map_id == 40:
                doors = o.screen_map.doors()
                go_to(r, mem, doors[0] if doors else (n.x, n.y + 6))
            elif n.map_id == 0:
                go_to(r, mem, _toward_route_1(o))
            else:
                goal = (n.x, n.y - 8)
                res = go_to(r, mem, goal)
                if res.reason == "battle_started":
                    interrupted = (n.map_id, goal, observe(r).nav)
                    break
        assert interrupted, "no wild battle in the grass"
        map_id, goal, at = interrupted
        assert at.in_battle == "wild"
        for _ in range(60):  # leave the battle with RUN
            o = observe(r)
            if o.nav.in_battle == "none" and o.mode == "overworld":
                break
            if o.mode == "menu" and "RUN" in o.screen.menus[-1].options:
                select_visible_option(r, "RUN", epoch=r.epoch)
            elif o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
            else:
                r.wait(10, epoch=r.epoch)
        back = observe(r).nav
        assert (back.map_id, back.x, back.y) == (map_id, at.x, at.y)  # same cell after the battle
        res = go_to(r, mem, goal)  # the route resumes
        assert res.steps > 0 and res.reason in ("arrived", "battle_started", "no_way_closer_found", "max_steps")


def test_r13_catch_a_wild_pokemon_with_a_ball_from_the_bag(yes_no_state):
    """R13 (M08): in a wild battle, ITEM lists the bag ("POKé BALL × 5" is one option), throwing a ball is
    a menu selection, and the battle record says how it ended. The balls are put in the bag by a TEST FIXTURE
    RAM write (Runner.fixture_write); the game itself gives them later, after the parcel."""
    from pokemon_agent import battles
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to
    from pokemon_agent.options import Option, legal_options
    from pokemon_agent.rom_profile import BAG_COUNT, BAG_ITEMS, read_bag

    with Runner.open(ROM, fixture=True) as r:
        r.load_state(yes_no_state)
        _play_rival_battle(r)
        r.fixture_write(BAG_COUNT, bytes([1]))
        r.fixture_write(BAG_ITEMS, bytes([4, 5, 0xFF]))  # 5 POKé BALLs
        assert read_bag(r) == [("POKé BALL", 5)]
        mem = SpatialMemory()
        for _ in range(80):  # north into the Route 1 grass until a wild battle starts
            o = observe(r)
            if o.nav.in_battle == "wild":
                break
            if o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
            elif o.mode != "overworld":
                r.wait(10, epoch=r.epoch)
            elif o.nav.map_id == 40:
                go_to(r, mem, o.screen_map.doors()[0] if o.screen_map.doors() else (o.nav.x, o.nav.y + 6))
            else:
                go_to(r, mem, _toward_route_1(o) if o.nav.map_id == 0 else (o.nav.x, o.nav.y - 8))
        assert observe(r).nav.in_battle == "wild", "no wild battle in the grass"
        record, offered = battles.start("wild", 1), []
        for _ in range(120):
            o = observe(r)
            if o.nav.in_battle == "none" and o.mode == "overworld":
                break
            labels = [opt.label for opt in legal_options(o, mem)]
            offered += labels
            if "select ITEM" in labels:
                res = select_visible_option(r, "ITEM", epoch=r.epoch)
            elif ball := next((lb[len("select "):] for lb in labels if lb.startswith("select POKé BALL")), None):
                res = select_visible_option(r, ball, epoch=r.epoch)
                battles.note(record, Option("select", "ITEM"), (), set())
            elif o.mode == "dialogue":
                res = advance_one_page(r, epoch=r.epoch)
            else:
                r.wait(10, epoch=r.epoch)
                continue
            battles.note(record, Option("advance"), [" / ".join(p.lines) for p in res.text_pages], set())
        assert "select POKé BALL × 5" in offered and "select × 5" not in offered
        assert battles.outcome(record) == "caught it"
        assert read_party_count(r) == 2  # (the ball count stayed 5 in this fixture-made bag; not checked)


def _into_wild_battle(r, mem):
    from pokemon_agent.navigation import go_to
    for _ in range(80):  # north into the Route 1 grass until a wild battle starts
        o = observe(r)
        if o.nav.in_battle == "wild":
            return
        if o.mode == "dialogue":
            advance_one_page(r, epoch=r.epoch)
        elif o.mode != "overworld":
            r.wait(10, epoch=r.epoch)
        elif o.nav.map_id == 40:
            go_to(r, mem, o.screen_map.doors()[0] if o.screen_map.doors() else (o.nav.x, o.nav.y + 6))
        elif o.nav.map_id == 12 and (grass := [c for c in o.screen_map.grass if o.screen_map.path(c)]):
            go_to(r, mem, max(grass, key=lambda c: abs(c[0] - o.nav.x) + abs(c[1] - o.nav.y)))  # pace the grass
        else:
            go_to(r, mem, _toward_route_1(o) if o.nav.map_id == 0 else (o.nav.x, o.nav.y - 8))
    raise AssertionError("no wild battle in the grass")


def test_catch_option_throws_the_best_ball_and_says_if_it_was_caught_before(yes_no_state):
    """Owner, 2026-11-18: in wild battles one action throws the best ball in the bag (never the MASTER BALL) and
    says whether that Pokémon was caught before (Pokédex, A14). The GREAT BALL is 6th in the bag, so the list
    scrolls. Bag set by TEST FIXTURE RAM writes."""
    from pokemon_agent import battles
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import execute, legal_options, resolve
    from pokemon_agent.rom_profile import BAG_COUNT, BAG_ITEMS, read_bag

    with Runner.open(ROM, fixture=True) as r:
        r.load_state(yes_no_state)
        _play_rival_battle(r)
        items = [0x14, 1, 0x0B, 1, 0x1D, 1, 0x01, 1, 0x04, 5, 0x03, 3]  # POTION, ANTIDOTE, ESCAPE ROPE, MASTER BALL,
        r.fixture_write(BAG_COUNT, bytes([6]))                              # POKé BALL x5, GREAT BALL x3
        r.fixture_write(BAG_ITEMS, bytes(items + [0xFF]))
        assert read_bag(r)[-1] == ("GREAT BALL", 3) and read_bag(r)[3] == ("MASTER BALL", 1)
        assert observe(r).owned == {"CHARMANDER"}
        mem = SpatialMemory()
        _into_wild_battle(r, mem)
        record, labels_seen, thrown = battles.start("wild", 1), [], 0
        for _ in range(150):
            o = observe(r)
            if o.nav.in_battle == "none" and o.mode == "overworld":
                break
            opts = legal_options(o, mem)
            catch = next((opt for opt in opts if opt.kind == "catch"), None)
            if catch:
                from pokemon_agent.options import wild_level
                from pokemon_agent.prompt import describe
                assert 2 <= wild_level(o) <= 5 and "Levels: " in describe(o) and ", your CHARMANDER L" in describe(o)
                labels_seen.append(catch.label)
                res = execute(r, catch, epoch=r.epoch, memory=mem)
                assert res.termination == "completed", res
                thrown += 1
            elif o.mode == "choice" and any("YES" in m.options for m in o.screen.menus):  # give a nickname
                res = execute(r, next(opt for opt in opts if opt.arg == "YES"), epoch=r.epoch, memory=mem)
            elif o.mode == "naming":  # still "in battle" for the game
                res = execute(r, resolve("ANSWER: NAME Pidge", opts, o, mem)[0], epoch=r.epoch, memory=mem)
                assert res.reason == "name_entered", res
            elif o.mode == "dialogue":
                res = execute(r, opts[0], epoch=r.epoch, memory=mem)
            else:
                r.wait(10, epoch=r.epoch)
                continue
            battles.note(record, catch or opts[0], res.pages, set())
        assert labels_seen and labels_seen[0].startswith("try to catch it: throw a GREAT BALL (3 left; you have never "
                                                         "caught a "), labels_seen
        assert labels_seen[0].endswith("; a Pokémon that faints can no longer be caught)")
        assert battles.outcome(record) == "caught it", record["texts"]
        assert read_party_count(r) == 2 and len(observe(r).owned) == 2
        assert dict(read_bag(r))["GREAT BALL"] == 3 - thrown and dict(read_bag(r))["MASTER BALL"] == 1
        # the next wild battle, with two in the party: one action switches to the one just caught
        caught = read_party(r)[1].name
        assert caught == "PIDGE"
        _into_wild_battle(r, mem)
        for _ in range(60):
            o = observe(r)
            switch = next((opt for opt in legal_options(o, mem) if opt.kind == "switch"), None)
            if switch:
                break
            if o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
            else:
                r.wait(10, epoch=r.epoch)
        assert switch.label.startswith(f"switch to {caught} (selects PKMN")
        assert execute(r, switch, epoch=r.epoch, memory=mem).termination == "completed"
        for _ in range(60):  # "come back!" ... "Go! PIDGEY!", then the menu with PIDGEY's moves
            o = observe(r)
            if o.mode == "menu" and any("FIGHT" in m.options for m in o.screen.menus):
                break
            if o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
            else:
                r.wait(10, epoch=r.epoch)
        assert caught in {ln.text.strip() for ln in o.screen.free_text}
        assert [opt.arg for opt in legal_options(o, mem) if opt.kind == "switch"] == ["CHARMANDER"]


def test_one_step_fight_option_uses_the_move(yes_no_state):
    """In the battle menu, "use SCRATCH" selects FIGHT and then SCRATCH in one action (one model call a turn)."""
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to
    from pokemon_agent.options import Option, execute, legal_options

    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        select_visible_option(r, "YES", epoch=r.epoch)
        advance_until_not_dialogue(r)
        select_visible_option(r, "NO", epoch=r.epoch)
        for _ in range(200):  # until the battle menu
            o = observe(r)
            if o.mode == "menu" and "FIGHT" in o.screen.menus[-1].options:
                break
            if o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
            elif o.mode == "overworld":
                _walk_or_wait(r, _toward_lab_door(o))
            else:
                r.wait(10, epoch=r.epoch)
        opts = legal_options(observe(r))
        fight = [o for o in opts if o.kind == "fight"]
        assert [o.arg for o in fight] == ["SCRATCH", "GROWL"] and fight[0].label.startswith("use SCRATCH")
        res = execute(r, Option("fight", "SCRATCH"), r.epoch)
        assert res.termination == "completed" and res.inputs[-1] == "a"
        pages = []
        for _ in range(60):  # the attack animation runs before its text
            if "used SCRATCH!" in " ".join(pages):
                break
            o = observe(r)  # watch only: the move's text types out and moves on by itself
            if o.screen.dialogue:
                pages.append(" ".join(ln.text for ln in o.screen.dialogue.lines))
            r.wait(4, epoch=r.epoch)
        assert "used SCRATCH!" in " ".join(pages)


def test_r17_finish_naming_keeps_the_usual_name(yes_no_state):
    """R17: RUN004 said YES to "give a nickname?" and spent 190 decisions on the keyboard pressing A, B, up and down;
    START was not offered. "finish naming" (START) leaves the keyboard and keeps the Pokémon's own name."""
    from pokemon_agent.options import execute, legal_options
    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        select_visible_option(r, "YES", epoch=r.epoch)
        advance_until_not_dialogue(r)
        select_visible_option(r, "YES", epoch=r.epoch)  # yes, give a nickname
        obs = wait_mode(r, leave=("dialogue", "choice", "transition", "unknown"))
        assert obs.mode == "naming"
        finish = legal_options(obs)[0]
        assert finish.label.startswith("press start (finish naming")
        execute(r, finish, r.epoch)
        for _ in range(10):
            if observe(r).mode != "transition":
                break
            r.wait(10, epoch=r.epoch)
        assert observe(r).mode != "naming" and [m.name for m in read_party(r)] == ["CHARMANDER"]


def test_name_answer_types_a_nickname_on_the_keyboard(yes_no_state):
    """Owner, 2026-11-18: nicknaming in one decision. `ANSWER: NAME Ember` types E-M-B-E-R with checked cursor moves
    and finishes with START; the party then shows the nickname."""
    from pokemon_agent.options import execute, legal_options, resolve

    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        select_visible_option(r, "YES", epoch=r.epoch)
        advance_until_not_dialogue(r)
        select_visible_option(r, "YES", epoch=r.epoch)  # yes, give a nickname
        obs = wait_mode(r, leave=("dialogue", "choice", "transition", "unknown"))
        opts = legal_options(obs, None)
        assert resolve("ANSWER: 2", opts, obs)[1] == "Give the name: ANSWER: NAME <letters>."
        option, why = resolve('Fire type. ANSWER: NAME "Ember"', opts, obs)
        assert option.label == 'type the name "EMBER" and finish', why
        res = execute(r, option, epoch=r.epoch)
        assert (res.termination, res.reason) == ("completed", "name_entered"), res
        for _ in range(40):
            if read_party(r):
                break
            advance_until_not_dialogue(r)
            r.wait(10, epoch=r.epoch)
        assert read_party(r)[0].name == "EMBER"


def test_tall_grass_is_marked_on_the_screen_grid(yes_no_state):
    """TEST-FREE2 (20261118-095117): asked to catch a wild Pokémon, the agent paced (8,9)-(9,9) on Route 2 for 100+
    decisions; nothing said where the grass was. Route 1's grass cells are now `,` on the grid (walkable)."""
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to
    from pokemon_agent.prompt import describe

    with Runner.open(ROM) as r:
        r.load_state(yes_no_state)
        _play_rival_battle(r)
        mem, o = SpatialMemory(), observe(r)
        for _ in range(60):
            o = observe(r)
            if o.mode == "overworld" and o.nav.map_id == 12 and o.screen_map.grass:
                break
            if o.mode == "dialogue":
                advance_one_page(r, epoch=r.epoch)
            elif o.mode != "overworld" or o.nav.in_battle != "none":
                r.wait(10, epoch=r.epoch)
            elif o.nav.map_id == 40:
                go_to(r, mem, o.screen_map.doors()[0] if o.screen_map.doors() else (o.nav.x, o.nav.y + 6))
            else:
                go_to(r, mem, _toward_route_1(o) if o.nav.map_id == 0 else (o.nav.x, o.nav.y - 3))
        assert o.nav.map_id == 12 and o.screen_map.grass
        assert all(o.screen_map.cells[c] == "." for c in o.screen_map.grass if c != (o.nav.x, o.nav.y))
        assert " ," in o.screen_map.text() and "Tall grass on screen:" in describe(o)


def test_teach_an_hm_from_the_bag_and_use_it_from_the_party_menu(yes_no_state):
    """Later game: HM01 from the bag (START, ITEM, HM01, USE, YES), the party screen says ABLE / NOT ABLE instead of
    HP (it was read as dialogue, so A taught whoever the cursor was on), then CUT from POKéMON, CHARMANDER.
    Bag set by TEST FIXTURE RAM writes."""
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.options import execute, legal_options
    from pokemon_agent.rom_profile import BAG_COUNT, BAG_ITEMS

    plan = ["press start", "select ITEM", "select HM01", "select USE", "select YES",
            "select CHARMANDER (ABLE to learn it)", "select CANCEL", "select POKéMON", "select CHARMANDER",
            "select CUT"]
    with Runner.open(ROM, fixture=True) as r:
        r.load_state(yes_no_state)
        _play_rival_battle(r)
        r.fixture_write(BAG_COUNT, bytes([1]))
        r.fixture_write(BAG_ITEMS, bytes([0xC4, 1, 0xFF]))  # HM01
        mem = SpatialMemory()
        for _ in range(80):
            if not plan:
                break
            o = observe(r)
            opts = legal_options(o, mem)
            want = next((x for x in opts if x.label.startswith(plan[0])), None)
            want = want or next((x for x in opts if x.kind == "advance"), None)
            if want is None:
                r.wait(20, epoch=r.epoch)
                continue
            if execute(r, want, o.ref[0], mem).termination == "completed" and want.label.startswith(plan[0]):
                if plan[0] == "press start":  # pressed during the rival's exit scene, it opens nothing
                    r.wait(20, epoch=r.epoch)
                    if observe(r).mode != "menu":
                        continue
                plan.pop(0)
            if plan and plan[0] == "select CANCEL":
                assert [m for m, _ in read_party(r)[0].moves][-1] == "CUT"
        assert not plan
