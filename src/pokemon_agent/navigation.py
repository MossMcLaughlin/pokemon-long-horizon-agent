"""Navigation skill: multi-step movement built from checked `step` calls.

Never assumes a tile from an input: each step's observed result updates memory and
decides what happens next. Stops (interrupted) on anything that is not plain walking.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pokemon_agent import controller
from pokemon_agent.environment import observe
from pokemon_agent.memory import BLOCKED_AVOID, DELTAS, Lead, SpatialMemory
from pokemon_agent.runner import Runner

MAX_REPLANS = 3
MAX_ATTEMPTS_PER_MOVE = 3  # turn + move, plus one retry after input_ignored
EXPLORE_STEPS = 24  # per explore call: about one and a half screens, then the model decides again


@dataclass
class SkillResult:
    status: str  # completed | interrupted | blocked | failed | rejected
    reason: str
    steps: int = 0  # confirmed position changes
    actions: list = field(default_factory=list)  # controller ActionResults, in order

    @property
    def last(self):
        return self.actions[-1] if self.actions else None


def _move(runner: Runner, memory: SpatialMemory, direction: str, out: SkillResult):
    """One intended move: repeat `step` through turn_only / one input_ignored. Returns last result.

    The first move of a skill call often comes right after a battle or text closed, when the game ignores input for
    ~14 frames with nothing on screen to show it (measured after a wild battle in Viridian Forest: a step 0-12 frames
    after the overworld settled did nothing, 16+ walked). Facing the same way, that looks like a wall bump, and two
    of them (after two battles) closed RUN011's only way north for good. So a no_progress on the first move is
    tried once more and only the second one counts as a possible blockage."""
    res = None
    ignored = 0
    first = not out.actions
    for _ in range(MAX_ATTEMPTS_PER_MOVE):
        res = controller.step(runner, direction, epoch=runner.epoch)
        out.actions.append(res)
        if first and ignored == 0 and res.reason == "no_progress":
            ignored += 1
            continue
        memory.record_step(direction, res)
        if res.reason == "turn_only":
            continue
        if res.reason == "input_ignored" and ignored == 0:
            ignored += 1
            continue
        break
    if res is not None and res.reason == "position_changed":
        out.steps += 1
    return res


def navigate_to(runner: Runner, memory: SpatialMemory, goal: tuple[int, int], max_steps: int = 200) -> SkillResult:
    """Walk to `goal` on the current map along known moves; replan around new blockages."""
    out = SkillResult("failed", "")
    replans = 0
    while True:
        obs = observe(runner)
        if obs.mode != "overworld" or obs.nav.status != "current":
            return _finish(out, "rejected" if not out.actions else "interrupted", f"mode_{obs.mode}")
        here = (obs.nav.x, obs.nav.y)
        memory.note_position(obs.nav, obs.screen_map)
        if here == goal:
            return _finish(out, "completed", "arrived")
        path = memory.path(obs.nav.map_id, here, goal)
        if path is None:
            return _finish(out, "failed", "no_known_path")
        for direction in path:
            if out.steps >= max_steps:
                return _finish(out, "failed", "max_steps")
            res = _move(runner, memory, direction, out)
            if res.reason != "position_changed":
                break
        else:
            continue  # path walked; loop re-checks arrival
        if res.termination in ("interrupted", "rejected", "emulator_stopped", "uncertain"):
            return _finish(out, "interrupted", res.reason)
        replans += 1
        if replans > MAX_REPLANS:
            return _finish(out, "blocked", res.reason)


def explore(runner: Runner, memory: SpatialMemory, direction: str, max_steps: int = EXPLORE_STEPS) -> SkillResult:
    """Walk `direction` as far as the visible ground allows, looking again after every step.

    Uses the screen map (A11): heads for the reachable walkable cell furthest that way, never
    steps on a door by accident, never bumps a known-blocked cell. Stops when nothing lies
    further that way, when a door never seen before on this map or more people than at the start come into
    view (the model should decide what to do with them), on any interruption, or after `max_steps` steps.
    Without a screen map it falls back to memory leads (`_explore_memory`).
    """
    out = SkillResult("failed", "")
    people = None
    tries = 0
    while out.steps < max_steps and tries < 2 * max_steps:  # a bump adds no step (TEST-FREE3 bumped for 3 hours)
        tries += 1
        obs = observe(runner)
        if obs.mode != "overworld" or obs.nav.status != "current":
            return _finish(out, "rejected" if not out.actions else "interrupted", f"mode_{obs.mode}")
        known = {c for c, ch in memory.map(obs.nav.map_id).seen.items() if ch == "D"}  # before this screen
        memory.note_position(obs.nav, obs.screen_map)
        smap = obs.screen_map
        if smap is None:
            return _explore_memory(runner, memory, direction, max_steps, out)
        if people is None:
            people = len(smap.people())
        elif set(smap.doors()) - known or len(smap.people()) > people:  # people wander: count them only
            return _finish(out, "completed", "new_door_or_person_in_view")
        else:
            people = max(people, len(smap.people()))
        route = smap.furthest(direction, memory.map(obs.nav.map_id).avoided())
        if not route:
            return _finish(out, "completed" if out.steps else ("blocked" if out.actions else "failed"),
                           "no_more_ground_that_way")
        if (obs.nav.x, obs.nav.y, route[0]) in memory.map(obs.nav.map_id).warps:
            # the next step would leave this map through a known exit (sideways: down into Route 1 while exploring
            # left along Viridian's bottom row; straight on: Pewter's south edge onto Route 2, RUN008 #1655-1665, where
            # "explore down" and "explore up" crossed back and forth): exploring stays on the map; only an edge never
            # crossed is walked off (it shows what lies there)
            return _finish(out, "completed" if out.steps else "blocked", "next_step_leaves_the_map")
        res = _move(runner, memory, route[0], out)
        if res.reason in ("position_changed", "no_progress"):
            continue
        return _finish(out, "interrupted" if res.termination != "completed" else "completed", res.reason)
    return _explore_end(out, max_steps)


def _explore_memory(runner: Runner, memory: SpatialMemory, direction: str, max_steps: int, out: SkillResult) -> SkillResult:
    """Memory-only exploring: go to the open lead furthest toward `direction` and try its edge."""
    tries = 0
    while out.steps < max_steps and tries < 2 * max_steps:
        tries += 1
        obs = observe(runner)
        if obs.mode != "overworld" or obs.nav.status != "current":
            return _finish(out, "rejected" if not out.actions else "interrupted", f"mode_{obs.mode}")
        here = (obs.nav.x, obs.nav.y)
        lead = memory.frontier(obs.nav.map_id, here, direction)
        if lead is None:
            if out.steps:
                return _finish(out, "completed", "no_more_leads_that_way")
            return _finish(out, "blocked" if out.actions else "failed", "no_more_leads_that_way")
        if lead.cell != here:
            sub = navigate_to(runner, memory, lead.cell, max_steps - out.steps)
            out.actions += sub.actions
            out.steps += sub.steps
            if sub.status != "completed":
                return _finish(out, sub.status, sub.reason)
        res = _move(runner, memory, lead.direction, out)
        if res.reason in ("position_changed", "no_progress"):
            continue
        return _finish(out, "interrupted" if res.termination != "completed" else "completed", res.reason)
    return _explore_end(out, max_steps)


def _explore_end(out: SkillResult, max_steps: int) -> SkillResult:
    if out.steps >= max_steps:
        return _finish(out, "completed", "max_steps")
    return _finish(out, "completed" if out.steps else "blocked", "max_tries")


UNREACHED = ("unreachable", "no_way_closer_found", "known_blocked_step")


def go_to(runner: Runner, memory: SpatialMemory, goal: tuple[int, int], max_steps: int = 60) -> SkillResult:
    """Walk to a cell on the current map (`_go_to`), and remember on the map how often no way was found to it
    (options stop offering an off-screen target that failed twice; arriving clears it)."""
    m = memory.map(observe(runner).nav.map_id)
    out = _go_to(runner, memory, goal, max_steps)
    if out.reason in UNREACHED:
        m.unreached[goal] += 1
    elif out.reason == "arrived":
        m.unreached.pop(goal, None)
    return out


def _go_to(runner: Runner, memory: SpatialMemory, goal: tuple[int, int], max_steps: int = 60) -> SkillResult:
    """Walk to a cell on the current map along a route planned before each step (`SpatialMemory.route`): over
    cells already seen anywhere on the map, or through never-seen cells within 2x the screen around the player.
    No route at all -> "unreachable" at once, before any step (owner, after RUN009: walks to impossible cells
    wandered for dozens of steps). Stops on arrival, on any interruption (a door changes the map: that is often
    the point), when the route closes while walking, or when the goal is one step away and that step already
    failed BLOCKED_AVOID times."""
    out = SkillResult("failed", "")
    pushed = False
    tries = 0
    bumped: set = set()  # (cell, direction) that did not move during this call
    while out.steps < max_steps and tries < 2 * max_steps:
        tries += 1
        obs = observe(runner)
        if obs.mode != "overworld" or obs.nav.status != "current":
            return _finish(out, "rejected" if not out.actions else "interrupted", f"mode_{obs.mode}")
        memory.note_position(obs.nav, obs.screen_map)
        here = (obs.nav.x, obs.nav.y)
        if here == goal:
            smap = obs.screen_map
            if smap is not None and smap.cells.get(goal) == "D" and not pushed:
                pushed = True  # an exit mat triggers when you walk off it, into the blocked side (the map edge)
                last = next((a for a in reversed(out.actions) if a.reason == "position_changed"), None)
                order = dict.fromkeys(["down", _direction(last) if last else "down", "up", "left", "right"])
                for direction in order:
                    dx, dy = DELTAS[direction]
                    if smap.cells.get((goal[0] + dx, goal[1] + dy)) != "#":
                        continue
                    res = _move(runner, memory, direction, out)
                    if "map_changed" in res.outcomes or res.termination != "completed":
                        return _finish(out, "interrupted" if res.termination != "completed" else "completed", res.reason)
            return _finish(out, "completed", "arrived")
        smap = obs.screen_map
        route = memory.route(obs.nav.map_id, here, goal, smap.cells if smap else None, bool(smap and smap.surfing))
        if not route:
            return _finish(out, "blocked", "no_way_closer_found" if out.steps else "unreachable")
        known = memory.map(obs.nav.map_id).blocked[(*here, route[0])] >= BLOCKED_AVOID
        if known and (len(route) == 1 or (here, route[0]) in bumped):  # (a route only through bumped moves, D-108)
            return _finish(out, "blocked", "known_blocked_step")
        res = _move(runner, memory, route[0], out)
        if res.reason == "no_progress":
            bumped.add((here, route[0]))
        if res.reason in ("position_changed", "no_progress"):
            continue  # look again: new cells on screen, a failed step now counted, people moved
        return _finish(out, "interrupted" if res.termination != "completed" else "completed", res.reason)
    return _finish(out, "completed", "max_steps")


TALK_TRIES = 4  # walk there, face + A; people wander, so look again and follow them
FOLLOW_RADIUS = 2


def _talk_spot(smap, target, here, reach):
    """(cell to stand on, direction to face) for talking to `target`, nearest by planned route (`reach(cell)` =
    `SpatialMemory.route` from here: seen cells, or unseen ones near by). Next to it first; across one blocked cell
    (a shop counter) only when no cell next to it is reachable. None: no way to it (an item ball in a closed pocket)."""
    for gap in (1, 2):
        best = None
        for d, (dx, dy) in DELTAS.items():
            cell = (target[0] - gap * dx, target[1] - gap * dy)
            between = (target[0] - dx, target[1] - dy)
            if smap.cells.get(cell, ".") != "." or (gap == 2 and smap.cells.get(between) != "#"):
                continue
            route = [] if cell == here else reach(cell)
            if route is not None and (best is None or len(route) < best[0]):
                best = (len(route), cell, d)
        if best:
            return best[1:]
    return None


def talk_to(runner: Runner, memory: SpatialMemory, target: tuple[int, int], max_steps: int = 40,
            press: bool = True) -> SkillResult:
    """`_talk_to` (with `press` False: only walk next to it and face it, e.g. water or a tree), remembering on the map a target no cell next to which could be reached (options stop offering it
    after two such failures, as for GO targets: RUN009 tried one item ball in a closed pocket of the forest 6 times)."""
    m = memory.map(observe(runner).nav.map_id)
    out = _talk_to(runner, memory, target, max_steps, press)
    if out.reason in ("no_reachable_cell_next_to_target", "could_not_get_next_to_target"):
        m.unreached[target] += 1
    elif out.status == "completed":
        m.unreached.pop(target, None)
    return out


def _talk_to(runner: Runner, memory: SpatialMemory, target: tuple[int, int], max_steps: int = 40,
             press: bool = True) -> SkillResult:
    """Walk next to the person or thing on visible cell `target`, face it, press A. Completed when a text
    box (or menu) opens. A person who walks off is followed if still within FOLLOW_RADIUS of where they were."""
    out = SkillResult("failed", "")
    person = None
    for _ in range(TALK_TRIES):
        obs = observe(runner)
        if obs.mode != "overworld" or obs.nav.status != "current" or obs.screen_map is None:
            return _finish(out, "rejected" if not out.actions else "interrupted", f"mode_{obs.mode}")
        smap, here = obs.screen_map, (obs.nav.x, obs.nav.y)
        if target not in smap.cells or target == here:
            return _finish(out, "rejected", "target_not_on_screen" if target not in smap.cells else "target_is_you")
        if person is None:
            person = smap.cells[target] == "P"
        elif person and smap.cells[target] != "P":
            near = [c for c in smap.people() if abs(c[0] - target[0]) + abs(c[1] - target[1]) <= FOLLOW_RADIUS]
            if not near:
                return _finish(out, "blocked", "person_walked_away")
            target = min(near, key=lambda c: abs(c[0] - target[0]) + abs(c[1] - target[1]))
        spot = _talk_spot(smap, target, here, lambda c: memory.route(obs.nav.map_id, here, c, smap.cells, smap.surfing))
        if spot is None:
            return _finish(out, "blocked", "no_reachable_cell_next_to_target")
        cell, facing = spot
        if cell != here:
            sub = go_to(runner, memory, cell, max_steps - out.steps)
            out.actions += sub.actions
            out.steps += sub.steps
            if sub.status == "interrupted":
                return _finish(out, sub.status, sub.reason)
            if sub.status != "completed" and not sub.steps:  # no way there at all
                return _finish(out, "blocked", "no_reachable_cell_next_to_target")
            continue  # look again: the person may have moved meanwhile
        if obs.nav.facing != facing:
            res = controller.step(runner, facing, epoch=runner.epoch)  # turns in place: the target cell is blocked
            out.actions.append(res)
            if res.reason == "position_changed":  # it was free after all (the person had moved)
                memory.record_step(facing, res)
                out.steps += 1
                continue
            if res.termination not in ("completed", "no_progress"):
                return _finish(out, "interrupted", res.reason)
            if res.reason == "input_ignored":  # the game ignored the turn (a script just ended): not facing it yet
                continue  # (RUN008 #1792: A was pressed facing away from the gym sign: "nothing to talk to")
        if not press:
            return _finish(out, "completed", "facing_target")
        res = controller.press_a_to_talk(runner, epoch=runner.epoch)
        out.actions.append(res)
        if res.termination == "completed":
            return _finish(out, "completed", res.reason)
        return _finish(out, "blocked", "nothing_to_talk_to_there")
    return _finish(out, "blocked", "could_not_get_next_to_target")


def _direction(res) -> str:
    """Direction of a confirmed 1-tile move, from its before/after positions."""
    b, a = res.before.nav, res.after.nav
    return {(0, -1): "up", (0, 1): "down", (-1, 0): "left", (1, 0): "right"}.get((a.x - b.x, a.y - b.y), "down")


def take_warp(runner: Runner, memory: SpatialMemory, map_id: int, cell: tuple[int, int], direction: str) -> SkillResult:
    """Walk to a known warp's start cell and step through it."""
    out = navigate_to(runner, memory, cell)
    if out.status != "completed":
        return out
    res = _move(runner, memory, direction, out)
    return _finish(out, "completed" if "map_changed" in res.outcomes else "interrupted", res.reason)


def _finish(out: SkillResult, status: str, reason: str) -> SkillResult:
    out.status, out.reason = status, reason
    return out


__all__ = ["SkillResult", "navigate_to", "explore", "go_to", "take_warp", "talk_to", "Lead", "DELTAS"]
