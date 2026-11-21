"""What the agent can do: the legal options for an observation, reading the model's answer, and carrying it out.

Options are built from the observation and memory only. A reply is a proposal: `resolve` accepts it only if it
names an offered option (or a GO/TALK cell that makes sense here), and says why otherwise.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from pokemon_agent import controller, navigation
from pokemon_agent.environment import Observation, observe
from pokemon_agent.memory import DELTAS, PAINTED, SpatialMemory
from pokemon_agent.runner import FrameLimitReached, Runner
from pokemon_agent.screen_map import SOLID

WAIT_FRAMES = 30
ACTION_MAX_FRAMES = 18_000  # 5 min of game time per chosen option, ~3x the longest ever (RUN 20261114-195720 explore, 5685)
PRESS_HOLD, PRESS_RELEASE = 2, 4
REPEAT_LIMIT = 2  # progress monitor: withhold an option after this many picks from the same spot


@dataclass(frozen=True)
class Option:
    kind: str  # go | talk | face | explore | warp | step | advance | select | press | wait | fight | catch | name
    arg: str = ""
    target: tuple = ()  # warp: (x, y, direction, to_map); go, talk: (x, y)
    note: str = ""  # facts shown to the model, e.g. counts; not part of the option's identity

    @property
    def label(self) -> str:
        if self.kind == "go" and not self.target:
            text = "GO x y: walk straight to a cell you can see (answer ANSWER: GO x y)"
        elif self.kind == "go":
            text = f"go to x {self.target[0]}, y {self.target[1]}"
        elif self.kind == "talk" and self.arg == "sign":
            text = f"read the sign at x {self.target[0]}, y {self.target[1]} (walks next to it, faces it, presses A)"
        elif self.kind == "face":
            text = (f"face the {self.arg} at x {self.target[0]}, y {self.target[1]} (walks next to it and faces it; "
                    f"then use {FIELD_MOVES[self.arg]} from the START menu's POKéMON list)")
        elif self.kind == "talk":
            text = f"talk to the {self.arg} at x {self.target[0]}, y {self.target[1]} (walks next to it, faces it, presses A)"
        elif self.kind == "warp":
            x, y, d, to_map = self.target
            text = f"take known exit at x {x}, y {y} going {d} (leads to map {to_map})"
        elif self.kind == "fight":
            text = f"use {self.arg} (selects FIGHT, then {self.arg})"
        elif self.kind == "name" and not self.arg:
            text = ("NAME <letters>: type a name of up to 10 capital letters A-Z and finish (answer ANSWER: NAME "
                    "<letters>)")
        elif self.kind == "name":
            text = f'type the name "{self.arg}" and finish'
        elif self.kind == "switch":
            text = f"switch to {self.arg} (selects PKMN, then {self.arg}, then SWITCH)"
        elif self.kind == "amount":
            text = f"set the amount to {self.arg} and confirm (up/down, then A)"
        elif self.kind == "catch":
            text = f"try to catch it: throw a {self.arg}"
        elif self.kind == "explore":
            text = f"explore {self.arg} (walk that way, stops when a new door or person comes into view)"
        else:
            text = f"{self.kind} {self.arg}".strip()
        return f"{text} {self.note}".rstrip()

    @property
    def short(self) -> str:
        """The label without its note and help text, for history lines."""
        return self.label[:len(self.label) - len(self.note)].rstrip().split(" (")[0]

    @property
    def key(self) -> tuple:
        return (self.kind, self.arg, self.target)


FIELD_MOVES = {"water": "SURF", "tree": "CUT"}  # D-103: a move that works on that cell when faced
FACE_CELLS = {"water": "~", "tree": "T"}
UNREACHED_LIMIT = 2  # an off-screen GO target with no way found this many times is not offered again (RUN008)


def _unreachable(memory: SpatialMemory, obs: Observation, cell) -> bool:
    return memory.map(obs.nav.map_id).unreached[cell] >= UNREACHED_LIMIT


def legal_options(obs: Observation, memory: SpatialMemory | None = None, start_map: int | None = None) -> list[Option]:
    if obs.mode == "overworld":
        opts = []
        if memory is not None and obs.nav.status == "current":
            here = (obs.nav.x, obs.nav.y)
            memory.note_position(obs.nav, obs.screen_map)
            if obs.screen_map is not None:
                opts += [Option("talk", look.split(",")[0], c) for c, look in sorted(obs.screen_map.looks.items())
                         if not _unreachable(memory, obs, c)]
                opts += [Option("talk", "sign", c) for c in obs.screen_map.signs() if not _unreachable(memory, obs, c)]
                opts += _face_options(obs, memory)
            visited = memory.map(obs.nav.map_id).visited
            smap = obs.screen_map
            for d in controller.DIRECTIONS:
                if smap is None and memory.frontier(obs.nav.map_id, here, d) is not None:
                    opts.append(Option("explore", d, note=_reach_note(visited, d)))
                elif (smap is not None and smap.furthest(d, memory.map(obs.nav.map_id).avoided()) is not None and smap.open_edge(d, memory.map(obs.nav.map_id).seen)
                      and (*here, d) not in memory.map(obs.nav.map_id).warps):  # more to see that way, not a known exit
                    leaves = " (open past this map's edge: leads to the next area)" if smap.off_map(d) else ""
                    opts.append(Option("explore", d, note=_reach_note(visited, d) + leaves))
                elif smap is not None and (edge := memory.map(obs.nav.map_id).unseen_edge(here, d, smap.cells)):
                    if all(o.target != edge for o in opts) and not _unreachable(memory, obs, edge):  # nothing new on screen that way: the nearest unseen ground
                        opts.append(Option("go", target=edge, note=f"(off screen: from there you see unseen ground {d})"))
            for d, cells in memory.map(obs.nav.map_id).ways_off().items():
                exit_cell = min(cells, key=lambda c: abs(c[0] - here[0]) + abs(c[1] - here[1]))
                if smap is not None and exit_cell not in smap.cells and not _unreachable(memory, obs, exit_cell):
                    # off screen now: offer the remembered way out
                    side = {"up": "north", "left": "west", "down": "south", "right": "east"}[d]
                    opts.append(Option("go", target=exit_cell, note=f"(off screen: the way off this map to the {side},"
                                                                       " seen before; it leads to the next area)"))
            reach = memory.reachable(obs.nav.map_id, here)
            for (x, y, d), (to_map, _, _) in sorted(memory.map(obs.nav.map_id).warps.items()):
                if (x, y) in reach:
                    dest = memory.map(to_map)
                    facts = [f"{len(dest.visited)} cells already walked", f"entered {dest.arrivals} times"]
                    if to_map == start_map:
                        facts.insert(0, "where this run started")
                    if word := memory.map(obs.nav.map_id).labels.get((x + DELTAS[d][0], y + DELTAS[d][1])):
                        facts.insert(0, f'"{word}" painted by the door: {PAINTED.get(word, "a building")}')
                    opts.append(Option("warp", target=(x, y, d, to_map), note=f"(map {to_map}: {'; '.join(facts)})"))
        # the free GO comes after the concrete moves: listed first, "ANSWER: 1" picked the bare template (RUN007)
        free = [Option("go")] if memory is not None and obs.nav.status == "current" else []
        return (opts + free + [Option("step", d) for d in controller.DIRECTIONS]
                + [Option("press", "a"), Option("press", "start")])
    if obs.mode == "dialogue":
        return [Option("advance")] + _amount_options(obs)
    if obs.mode in ("choice", "menu"):
        if not any(m.cursor_row is not None or m.inline_cursor for m in obs.screen.menus):
            # only hollow ▷ cursors (e.g. the Mart's "Thank you!" under BUY/SELL/QUIT): no menu takes input, the
            # text waits for a button; selecting would only ever return cursor_not_visible (RUN011, 2026-11-20)
            if amount_shown(obs):  # the shop's amount box over its item list: up/down change the amount
                return _amount_options(obs) + [Option("press", "b", note="(cancel)"), Option("wait")]
            return [Option("press", "a"), Option("press", "b"), Option("wait")]
        labels = [o for m in obs.screen.menus if not m.inline_cursor for o in m.options]
        return (_fight_options(obs, labels) + _switch_options(obs, labels) + _catch_options(obs, labels)
                + [Option("select", label) for label in labels] + _amount_options(obs)
                + [Option("press", "b")])
    if obs.mode == "naming":  # the letter keyboard: START finishes at once (with the letters typed so far, or the
        # Pokémon's own name when none); A types the letter under the cursor, B deletes one
        return ([Option("press", "start", note="(finish naming: keeps the letters typed, or the usual name if none)"),
                 Option("name")]
                + [Option("press", "a", note="(type the letter under the cursor)"), Option("press", "b", note="(delete a letter)")]
                + [Option("press", d) for d in controller.DIRECTIONS])
    if obs.mode == "battle":  # animations / HP bars between battle texts and menus: nothing to decide
        return [Option("wait")]
    # anything else (a quantity chooser such as "×01 ¥200", a Pokédex page, a fade): buttons; up/down change amounts
    if amount_shown(obs):  # in the game the shop's amount box is drawn with no cursor anywhere: mode "unknown"
        return _amount_options(obs) + [Option("press", "b", note="(cancel)"), Option("wait")]
    return [Option("press", "a"), Option("press", "b"), Option("press", "up"), Option("press", "down"), Option("wait")]


def _fight_options(obs: Observation, labels: list[str]) -> list[Option]:
    """In the battle menu: each move of the Pokémon on screen with PP left, as one action (FIGHT, then the move),
    so a turn costs one decision instead of two."""
    if "FIGHT" not in labels or not obs.party:
        return []
    shown = {ln.text.strip() for ln in obs.screen.free_text}
    mon = next((m for m in obs.party if m.name in shown and m.hp > 0), obs.party[0])
    return [Option("fight", move, note=f"({pp} PP left)") for move, pp in mon.moves if pp > 0]


def _switch_options(obs: Observation, labels: list[str]) -> list[Option]:
    """In the battle menu: send out another Pokémon that can still fight, as one action."""
    if "FIGHT" not in labels or "PKMN" not in labels or len(obs.party) < 2:
        return []
    shown = {ln.text.strip() for ln in obs.screen.free_text}
    out = next((m for m in obs.party if m.name in shown and m.hp > 0), None)
    return [Option("switch", m.name, note=f"(L{m.level}, {m.hp}/{m.max_hp} HP" + (f", {m.status}" if m.status != "OK"
                                                                                 else "") + ")")
            for m in obs.party if m is not out and m.hp > 0 and m.name != (out.name if out else None)]


BALLS = ("ULTRA BALL", "GREAT BALL", "POKé BALL")  # best first; never the MASTER BALL (kept for one special catch)


def wild_enemy(obs: Observation) -> str:
    """The wild Pokémon's name as the battle screen prints it (top left), or "" when not in a wild battle."""
    if obs.nav.in_battle != "wild" or obs.screen is None:
        return ""
    return next((ln.text.strip() for ln in obs.screen.free_text if ln.row <= 1 and ln.text.strip()
                 and ":" not in ln.text), "")


def wild_level(obs: Observation) -> int | None:
    """The wild Pokémon's level as the battle screen prints it (":L3" under its name)."""
    if obs.nav.in_battle != "wild" or obs.screen is None:
        return None
    return next((level for row, level in obs.screen.levels if row <= 3), None)  # the enemy's is the top one


def caught_note(obs: Observation) -> str:
    """Whether the wild Pokémon on screen is marked caught in the Pokédex (A14)."""
    enemy = wild_enemy(obs)
    if not enemy:
        return ""
    return (f"you have caught a {enemy} before" if enemy in obs.owned
            else f"you have never caught a {enemy}: it would be a new Pokémon for your team and Pokédex")


def _catch_options(obs: Observation, labels: list[str]) -> list[Option]:
    """In a wild battle's menu: throw the best ball in the bag as one action (ITEM, then the ball)."""
    if obs.nav.in_battle != "wild" or "FIGHT" not in labels or "ITEM" not in labels:
        return []
    have = dict(obs.bag)
    ball = next((b for b in BALLS if have.get(b)), None)
    if ball is None:
        return []
    why = caught_note(obs)
    return [Option("catch", ball, note=f"({have[ball]} left" + (f"; {why}" if why else "")
                   + "; a Pokémon that faints can no longer be caught)")]


AMOUNT = re.compile(r"×\s*\d+")


def _amount_options(obs: Observation) -> list[Option]:
    """A box showing an amount without a cursor (a shop's "×01 ¥200", tossing items): up/down change it, A confirms."""
    if amount_shown(obs) is None:
        return []
    raw = [Option("press", "up", note="(more)"), Option("press", "down", note="(fewer)"),
           Option("press", "a", note="(confirm the amount)")]
    now = amount_shown(obs)
    if not now or not now[1] or obs.money is None:
        return raw
    unit = now[1] // now[0]
    can = min(AMOUNT_MAX, obs.money // unit) if unit else 0
    return [Option("amount", str(k), note=f"(¥{k * unit} of your ¥{obs.money})") for k in AMOUNT_CHOICES if k <= can] + raw


AMOUNT_NOW = re.compile(r"×\s*(\d+)(?:\s+¥\s*(\d+))?")
AMOUNT_CHOICES = (1, 2, 3, 5, 10)
AMOUNT_MAX = 99


def amount_shown(obs: Observation) -> tuple[int, int | None] | None:
    """(amount, total price or None) in the box showing an amount without a cursor, while it takes input: once a text
    box opens below it ("POKé BALL? That will be ¥600. OK?") the box stays drawn but the amount is chosen."""
    if obs.screen is None or obs.screen.dialogue is not None:
        return None
    for b in obs.screen.boxes:
        if not b.is_menu:
            for ln in b.lines:
                if m := AMOUNT_NOW.search(ln.text):
                    return int(m.group(1)), int(m.group(2)) if m.group(2) else None
    return None


FIGHT_MENU_POLLS = 20  # x 4 frames: the move list appears a few frames after FIGHT is confirmed
MAX_BAG_SCROLL = 20  # down presses while looking for a ball in the bag list (the bag holds at most 20 items)


def _reach_note(visited, direction: str) -> str:
    """How far the agent has walked `direction` on this map (novelty hint, from memory)."""
    if not visited:
        return ""
    axis, sign = {"up": (1, -1), "down": (1, 1), "left": (0, -1), "right": (0, 1)}[direction]
    edge = max(c[axis] * sign for c in visited) * sign
    return f"(never walked {direction} past {'xy'[axis]} {edge} on this map)"


def parse_choice(reply: str, n: int) -> int | None:
    """`ANSWER: <n>` anywhere, or a reply that is just a number."""
    m = re.search(r"ANSWER:\s*(\d+)", reply or "", re.IGNORECASE) or re.fullmatch(r"\s*(\d+)\s*\.?\s*", reply or "")
    if not m:
        return None
    k = int(m.group(1))
    return k - 1 if 1 <= k <= n else None


def parse_go(reply: str, verb: str = "GO") -> tuple[int, int] | None:
    m = re.search(rf"ANSWER:\s*{verb}\b[^\d\n-]*(-?\d+)[^\d\n-]+(-?\d+)", reply or "", re.IGNORECASE)
    return (int(m.group(1)), int(m.group(2))) if m else None  # (-1 is one cell past the top or left edge)


def parse_replan(reply: str) -> str | None:
    """The picker's `REPLAN: <few words>` line (the plan is finished or contradicted by what it sees), or None."""
    m = re.search(r"^\s*REPLAN:\s*(.+)$", reply or "", re.IGNORECASE | re.MULTILINE)
    return " ".join(m.group(1).split()[:15]) if m else None



@dataclass(frozen=True)
class Outcome:
    """What one chosen option did (a controller action or a whole skill)."""

    termination: str
    reason: str
    frames: int
    inputs: tuple[str, ...]
    steps: int = 0
    map_changes: int = 0
    pages: tuple[str, ...] = ()


def _from_action(res: controller.ActionResult) -> Outcome:
    return Outcome(res.termination, res.reason, res.frames, tuple(res.inputs),
                   int(res.reason == "position_changed"), int("map_changed" in res.outcomes),
                   tuple(" / ".join(p.lines) for p in res.text_pages))


def execute(runner: Runner, option: Option, epoch: int, memory: SpatialMemory | None = None) -> Outcome:
    """Carry out one chosen option within ACTION_MAX_FRAMES, whatever loop a skill gets into (TEST-FREE3: an explore
    bumped one wall for 3 hours and filled the disk with recorded frames)."""
    start = runner.frame_count
    runner.frame_limit = start + ACTION_MAX_FRAMES
    try:
        return _execute(runner, option, epoch, memory)
    except FrameLimitReached:
        return Outcome("budget_exhausted", "action_frame_limit", runner.frame_count - start, ())
    finally:
        runner.frame_limit = None


def _execute(runner: Runner, option: Option, epoch: int, memory: SpatialMemory | None = None) -> Outcome:
    if epoch != runner.epoch:
        return Outcome("rejected", "stale_epoch", 0, ())
    if option.kind in ("explore", "warp", "go", "talk", "face"):
        if option.kind == "go":
            sk = navigation.go_to(runner, memory, option.target)
        elif option.kind == "talk":
            sk = navigation.talk_to(runner, memory, option.target)
        elif option.kind == "face":
            sk = navigation.talk_to(runner, memory, option.target, press=False)
        elif option.kind == "explore":
            sk = navigation.explore(runner, memory, option.arg)
        else:
            x, y, d, _ = option.target
            sk = navigation.take_warp(runner, memory, observe(runner).nav.map_id, (x, y), d)
        return Outcome(sk.status, sk.reason, sum(a.frames for a in sk.actions),
                       tuple(i for a in sk.actions for i in a.inputs), sk.steps,
                       sum("map_changed" in a.outcomes for a in sk.actions))
    return _from_action(_execute_action(runner, option, epoch, memory))


def _execute_action(runner: Runner, option: Option, epoch: int, memory) -> controller.ActionResult:
    if option.kind == "step":
        for i in range(2):  # the game ignores input for ~24 frames after a warp, ~14 after a battle: retry once
            res = controller.step(runner, option.arg, epoch=epoch)
            if i == 0 and res.reason == "no_progress":
                continue  # not counted as a bump: it may be the ignored first input (D-108, navigation._move)
            if memory is not None:
                memory.record_step(option.arg, res)
            if res.reason != "input_ignored":
                break
        return res
    if option.kind == "fight":
        first = controller.select_visible_option(runner, "FIGHT", epoch=epoch)
        if first.termination != "completed":
            return first
        for _ in range(FIGHT_MENU_POLLS):
            now = observe(runner)
            if now.mode == "menu" and any(option.arg in m.options for m in now.screen.menus):
                break
            runner.wait(4, epoch=epoch)
        second = controller.select_visible_option(runner, option.arg, epoch=epoch)
        return replace(second, frames=first.frames + second.frames, inputs=first.inputs + second.inputs)
    if option.kind == "catch":
        return _throw_ball(runner, option.arg, epoch)
    if option.kind == "switch":
        return _switch(runner, option.arg, epoch)
    if option.kind == "amount":
        return _set_amount(runner, int(option.arg), epoch)
    if option.kind == "name":
        return controller.type_name(runner, option.arg, epoch=epoch)
    if option.kind == "advance":
        return controller.advance_one_page(runner, epoch=epoch)
    if option.kind == "select":
        return controller.select_visible_option(runner, option.arg, epoch=epoch)
    if option.kind == "press":
        r = runner.press(option.arg, PRESS_HOLD, PRESS_RELEASE, epoch=epoch)
    else:
        r = runner.wait(WAIT_FRAMES, epoch=epoch)
    term = "rejected" if r.rejected else "emulator_stopped" if r.stopped else "completed"
    return controller.ActionResult(term, "stale_epoch" if r.rejected else option.kind, (), r.frames, r.inputs,
                                   None, None)


def _menu_with(runner: Runner, pick, epoch: int):
    """Wait (bounded) for a menu holding an option `pick(option)` accepts; that option's label, or None."""
    for _ in range(FIGHT_MENU_POLLS):
        now = observe(runner)
        found = next((o for m in (now.screen.menus if now.screen and now.mode in ("menu", "choice") else ())
                      for o in m.options if pick(o)), None)
        if found:
            return found
        runner.wait(4, epoch=epoch)
    return None


def _switch(runner: Runner, name: str, epoch: int) -> controller.ActionResult:
    """PKMN, the Pokémon's entry on the party screen ("PIDGEY 15/15"), then SWITCH: three checked selections."""
    done = []
    for pick in (lambda o: o == "PKMN", lambda o: o.rsplit(" ", 1)[0] == name and "/" in o, lambda o: o == "SWITCH"):
        label = _menu_with(runner, pick, epoch)
        if label is None:
            return controller.ActionResult("uncertain", "switch_menu_not_seen", (), sum(d.frames for d in done),
                                           tuple(i for d in done for i in d.inputs), None, observe(runner))
        res = controller.select_visible_option(runner, label, epoch=epoch)
        done.append(res)
        if res.termination != "completed":
            return res
    return replace(done[-1], frames=sum(d.frames for d in done), inputs=tuple(i for d in done for i in d.inputs))


def _set_amount(runner: Runner, want: int, epoch: int) -> controller.ActionResult:
    """Up/down one press at a time until the box shows ×want in two reads in a row, then A."""
    start, inputs, last = runner.frame_count, [], None
    for _ in range(2 * AMOUNT_MAX + FIGHT_MENU_POLLS):
        now = observe(runner)
        shown = amount_shown(now)
        if shown is None:
            break
        if shown == last:  # settled
            button = "a" if shown[0] == want else "up" if shown[0] < want else "down"
            runner.press(button, PRESS_HOLD, PRESS_RELEASE, epoch=epoch)
            inputs.append(button)
            if button == "a":
                return controller.ActionResult("completed", "amount_confirmed", (), runner.frame_count - start,
                                               tuple(inputs), None, observe(runner))
            shown = None
        last = shown
        runner.wait(4, epoch=epoch)
    return controller.ActionResult("uncertain", "amount_box_not_seen", (), runner.frame_count - start, tuple(inputs),
                                   None, observe(runner))


def _throw_ball(runner: Runner, ball: str, epoch: int) -> controller.ActionResult:
    """ITEM, then move ▶ down the bag list (it scrolls, so the shared menu helper cannot be used) until ▶ is seen on
    the ball in two reads in a row (the list is ready for input), then A. One down press per read, at most
    MAX_BAG_SCROLL."""
    first = controller.select_visible_option(runner, "ITEM", epoch=epoch)
    if first.termination != "completed":
        return first
    frames, inputs, last = first.frames, list(first.inputs), None
    for _ in range(FIGHT_MENU_POLLS + MAX_BAG_SCROLL):
        now = observe(runner)
        menus = now.screen.menus if now.mode == "menu" and now.screen else ()
        listed = [m for m in menus if "FIGHT" not in m.options and m.selected is not None]
        on = (listed[0].options[listed[0].selected], listed[0].options) if listed else None
        if on is not None and on == last:  # same cursor and list as the read before: settled
            if on[0].split(" ×")[0] == ball:
                r = runner.press("a", PRESS_HOLD, PRESS_RELEASE, epoch=epoch)
                return controller.ActionResult("completed", "ball_thrown", (), frames + r.frames,
                                               tuple(inputs + ["a"]), first.before, observe(runner))
            if on[0] == "CANCEL" or len(inputs) - len(first.inputs) >= MAX_BAG_SCROLL:
                break
            r = runner.press("down", PRESS_HOLD, PRESS_RELEASE, epoch=epoch)
            frames, inputs, on = frames + r.frames, inputs + ["down"], None
        last = on
        frames += runner.wait(4, epoch=epoch).frames
    return controller.ActionResult("uncertain", "ball_not_found_in_bag_list", (), frames, tuple(inputs),
                                   first.before, observe(runner))


def resolve(reply: str, options: list[Option], obs: Observation,
            memory: SpatialMemory | None = None) -> tuple[Option | None, str]:
    """The option a reply names: `ANSWER: GO x y` (visible cell, overworld) or `ANSWER: n`.
    Returns (option, "") or (None, why it was refused) so the retry can say what was wrong."""
    if m := re.search(r"ANSWER:\s*NAME\s*:?\s*\"?([A-Za-z]+)", reply or "", re.IGNORECASE):
        if not any(o.kind == "name" for o in options):
            return None, "NAME is only possible on the naming keyboard."
        name = m.group(1).upper()
        if len(name) > controller.NAME_MAX:
            return None, f"A name has at most {controller.NAME_MAX} letters."
        return Option("name", name), ""
    talk = parse_go(reply, "TALK")
    if talk is not None:
        smap = obs.screen_map
        if not any(o.kind == "go" for o in options) or smap is None:
            return None, "TALK is not available here."
        if talk not in smap.cells and memory is not None and memory.map(obs.nav.map_id).seen.get(talk) in ("S", "D"):
            near = _nearest_walkable(obs, memory, talk)  # a remembered sign off screen: walk there first
            if near is not None:
                return Option("go", target=near, note=f"(next to x {talk[0]}, y {talk[1]}, off screen: TALK it from "
                                                      "there)"), ""
        if memory is not None and _unreachable(memory, obs, talk):
            return None, (f"x {talk[0]}, y {talk[1]} could not be reached the last {UNREACHED_LIMIT} times you tried. "
                          "Pick another target or action.")
        if talk not in smap.cells or talk == (obs.nav.x, obs.nav.y):
            return None, f"x {talk[0]}, y {talk[1]} is not a cell you can see; TALK needs a visible cell with a person or sign."
        named = next((o for o in options if o.kind == "talk" and o.target == talk), None)
        kind = {"P": "person", "S": "sign"}.get(smap.cells[talk], "thing")
        return named or Option("talk", kind, talk), ""
    go = parse_go(reply)
    if go is not None:
        here = (obs.nav.x, obs.nav.y)
        if not any(o.kind == "go" for o in options) or obs.nav.status != "current":
            return None, "GO is not available here."
        if go == here:
            if (d := _exit_from(memory, obs.nav.map_id, here)) is not None:  # standing on an exit or a map's edge:
                return Option("step", d), ""  # going there means stepping through it
            return None, (f"You are already standing on x {go[0]}, y {go[1]}. If an exit is there, step through it "
                          "toward the edge (a step action), or pick another target.")
        if memory is not None and _unreachable(memory, obs, go):  # RUN008: "GO 12 9" failed 4 times in a row
            return None, (f"No way to x {go[0]}, y {go[1]} was found the last {UNREACHED_LIMIT} times you tried (the "
                          "ground between is blocked). Pick another target or action.")
        if memory is not None and not memory.map(obs.nav.map_id).inside(go):  # past this map's edge
            ways = memory.map(obs.nav.map_id).ways_off()
            side = "up" if go[1] < 0 else "left" if go[0] < 0 else "down" if go[1] > memory.map(
                obs.nav.map_id).limits.get("down", go[1]) else "right"
            if ways.get(side):  # walk off the map that way, through the remembered way out nearest the target
                return Option("go", target=min(ways[side], key=lambda c: abs(c[0] - go[0]) + abs(c[1] - go[1]))), ""
        if abs(go[0] - here[0]) + abs(go[1] - here[1]) > GO_MAX_DISTANCE and (
                memory is None or memory.seen_path(obs.nav.map_id, here, go,
                                                   obs.screen_map.cells if obs.screen_map else None) is None):
            return None, (f"x {go[0]}, y {go[1]} is too far and no remembered path leads there; pick a cell within "
                          f"{GO_MAX_DISTANCE} steps.")
        seen = memory.map(obs.nav.map_id).seen if memory is not None else {}
        cell = (obs.screen_map.cells if obs.screen_map is not None else {}).get(go) or seen.get(go)
        if cell in ("P", "S"):  # nobody can stand on a person or sign: walking to one means talking to it
            return resolve(f"ANSWER: TALK {go[0]} {go[1]}", options, obs, memory)
        surfing = obs.screen_map is not None and obs.screen_map.surfing
        if cell == "T" or cell == "~" and not surfing:  # walking onto it is impossible: go next to it and face it
            return Option("face", "tree" if cell == "T" else "water", _shore(obs, go, cell)), ""
        if cell in SOLID and not (cell == "~" and surfing):  # a wall or counter: go as close as the ground allows (the planner often names the goal)
            near = _nearest_walkable(obs, memory, go)
            if near is None:
                return None, (f"x {go[0]}, y {go[1]} is blocked (a wall, counter or object) and no walkable cell "
                              "next to it is known. GO to a walkable cell.")
            return Option("go", target=near, note=f"(as close as you can get to x {go[0]}, y {go[1]}: it is blocked)"), ""
        return Option("go", target=go), ""
    idx = parse_choice(reply, len(options))
    if idx is None:  # some models name the action instead of its number
        m = re.search(r"ANSWER:\s*(.+)", reply or "", re.IGNORECASE)
        named = [i for i, o in enumerate(options) if m and m.group(1).strip().lower().startswith(o.label.split(" (")[0].lower())]
        idx = named[0] if len(named) == 1 else None
    if idx is None:
        return None, "No valid ANSWER found."
    if options[idx].kind == "go" and not options[idx].target:
        return None, "Give the cell: ANSWER: GO x y."
    if options[idx].kind == "name" and not options[idx].arg:
        return None, "Give the name: ANSWER: NAME <letters>."
    return options[idx], ""


def _face_options(obs: Observation, memory: SpatialMemory) -> list[Option]:
    """The nearest visible water / small tree with walkable ground next to it, when a party Pokémon knows the move
    that works on it (SURF, CUT) and the player is not already surfing."""
    smap, here, out = obs.screen_map, (obs.nav.x, obs.nav.y), []
    known = {m for p in obs.party for m, _ in p.moves}
    for kind, ch in FACE_CELLS.items():
        if FIELD_MOVES[kind] not in known or smap.surfing:
            continue
        cells = [c for c, v in smap.cells.items() if v == ch and not _unreachable(memory, obs, c)
                 and any(smap.cells.get((c[0] + dx, c[1] + dy)) == "." for dx, dy in DELTAS.values())]
        if cells:
            out.append(Option("face", kind, min(cells, key=lambda c: abs(c[0] - here[0]) + abs(c[1] - here[1]))))
    return out


def _shore(obs: Observation, go, ch: str):
    """`go`, or (water far out) the visible cell of the same kind nearest it that has walkable ground next to it."""
    cells = obs.screen_map.cells if obs.screen_map is not None else {}
    edge = [c for c, v in cells.items() if v == ch
            and any(cells.get((c[0] + dx, c[1] + dy)) == "." for dx, dy in DELTAS.values())]
    return min(edge, key=lambda c: (abs(c[0] - go[0]) + abs(c[1] - go[1]), c)) if edge else go


def _exit_from(memory: SpatialMemory | None, map_id: int, cell) -> str | None:
    """The direction of a known exit from `cell`: a warp taken from it, or a remembered way off the map next to it."""
    if memory is None:
        return None
    m = memory.map(map_id)
    for (x, y, d) in m.warps:
        if (x, y) == cell:
            return d
    for d, cells in m.ways_off().items():
        if (cell[0] + DELTAS[d][0], cell[1] + DELTAS[d][1]) in cells:
            return d
    return None


def _nearest_walkable(obs: Observation, memory: SpatialMemory | None, goal: tuple[int, int]):
    """The walkable cell (on screen or remembered) nearest `goal` that a path from here reaches, within 3 cells."""
    here = (obs.nav.x, obs.nav.y)
    live = obs.screen_map.cells if obs.screen_map is not None else {}
    cells = (dict(memory.map(obs.nav.map_id).seen) if memory is not None else {}) | live
    near = sorted((abs(c[0] - goal[0]) + abs(c[1] - goal[1]), c) for c, ch in cells.items()
                  if ch == "." and c != here and min(c) >= 0 and abs(c[0] - goal[0]) + abs(c[1] - goal[1]) <= 3)
    for _, c in near:
        if memory is None or memory.seen_path(obs.nav.map_id, here, c, live) is not None:
            return c
    return None


GO_MAX_DISTANCE = 20  # GO may name a cell off screen (e.g. a door remembered by the planner); go_to walks toward it


def pick_key(spot: tuple, option: Option) -> tuple:
    """Exits count per map (a known exit is the same choice from any cell); others per exact spot."""
    return (spot[:2] if option.kind == "warp" else spot, option.key)
