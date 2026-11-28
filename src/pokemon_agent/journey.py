"""Where the agent has been: a name for each map from facts a player would know, and the trail of map visits.

Names come only from what the agent saw or did: the building it started in is "your home" (indoor maps linked to
the start map by doors, without going outside), the sign read next to a building's door ("RED's house"), the
people and objects met inside, and the Town Map location (A13). The trail lists every map entered, in order, so
walking in and out of the same houses shows as a pattern. Nothing here says where to go.
"""

from __future__ import annotations

import re
from collections import Counter, deque

from pokemon_agent.memory import DELTAS, PAINTED

VISITS_KEPT = 200
PEOPLE_NAMED = 3


def outdoors(state, mid: int) -> bool:
    return state.places.get(mid, "").endswith("(outdoors)")


def home(state) -> set[int]:
    """The building the game started in: the start map and the indoor maps reached from it by doors alone."""
    if state.start_map is None:
        return set()
    seen, todo = {state.start_map}, [state.start_map]
    while todo:
        mid = todo.pop()
        here = state.memory.maps.get(mid)  # read only: memory.map() would create an entry
        for (to, _, _) in (here.warps.values() if here else ()):
            if to not in seen and not outdoors(state, to):
                seen.add(to)
                todo.append(to)
        for other, m in list(state.memory.maps.items()):  # doors walked the other way
            if other not in seen and not outdoors(state, other) and any(t == mid for t, _, _ in m.warps.values()):
                seen.add(other)
                todo.append(other)
    return seen


SIGN_REACH = 6  # cells from a door to the sign that names it (Pewter's gym sign is 5 cells from the gym door)


def door_sign(state, mid: int) -> str:
    """The text of a sign read near the outdoor door that leads into `mid` (signs usually name the building): the
    nearest sign within SIGN_REACH whose own nearest door is this one, so a sign names one building only."""
    for outer, m in list(state.memory.maps.items()):
        signs = state.sign_texts.get(outer, {})
        doors = {(x + DELTAS[d][0], y + DELTAS[d][1]): to for (x, y, d), (to, _, _) in m.warps.items()}
        if mid not in doors.values() or not signs:
            continue
        dist = lambda a, b: abs(a[0] - b[0]) + abs(a[1] - b[1])  # noqa: E731
        near = []
        for k, text in signs.items():
            cell = tuple(int(v) for v in k.split(","))
            door = min(doors, key=lambda c: dist(c, cell))
            if doors[door] == mid and dist(door, cell) <= SIGN_REACH:
                near.append((dist(door, cell), text))
        if near:
            return min(near)[1]  # every page kept (state.SIGN_CHARS): "PEWTER CITY / POKéMON GYM / LEADER: BROCK"
    return ""


def painted(word: str) -> str:
    return f'"{word}" painted by the door ({PAINTED.get(word, "a building")})'


def blackout_jumps(state) -> set:
    """Decisions of the first map change after each blackout: it carries the player away, it is no way between maps."""
    lost = [int(m.group(1)) for s in state.story  # "#a-b ... lost (whole party fainted)", "#n the whole party fainted"
            if ("lost" in s or "party fainted" in s) and (m := re.match(r"#(?:\d+-)?(\d+) ", s))]
    return {min((at for _, at in state.visits if at > end), default=None) for end in lost}


def hops(state, start: int) -> dict[int, int]:
    """Map changes needed from `start` to every map, over moves the agent has made (consecutive visits, exits)."""
    links: dict[int, set] = {}
    jumps = blackout_jumps(state)
    for (a, _), (b, at) in zip(state.visits, state.visits[1:]):
        if at in jumps:
            continue  # the first map change after a blackout carries you away: no way between those maps
        links.setdefault(a, set()).add(b)
        links.setdefault(b, set()).add(a)
    for mid, m in list(state.memory.maps.items()):
        for to, _, _ in m.warps.values():
            links.setdefault(mid, set()).add(to)
            links.setdefault(to, set()).add(mid)
    dist, queue = {start: 0}, deque([start])
    while queue:
        mid = queue.popleft()
        for n in links.get(mid, ()):
            if n not in dist:
                dist[n] = dist[mid] + 1
                queue.append(n)
    return dist


def door_label(state, mid: int) -> str:
    """The word painted beside an outdoor door that leads into `mid` ("POKé", "MART"), or ""."""
    for m in list(state.memory.maps.values()):
        for (x, y, d), (to, _, _) in m.warps.items():
            if to == mid and (word := m.labels.get((x + DELTAS[d][0], y + DELTAS[d][1]))):
                return word
    return ""


def name(state, mid: int) -> str:
    """Short identity of a map: `map 37 (your home; MOM)`, `map 39 (sign: "RED's house"; young woman, ...)`."""
    tags = []
    if mid == state.start_map:
        tags.append("your home, where you started")
    elif mid in home(state):
        tags.append("your home")
    if outdoors(state, mid):
        tags.append(state.places[mid].split(" (")[0])
    elif word := door_label(state, mid):
        tags.append(painted(word))
    elif sign := door_sign(state, mid):
        tags.append(f'sign at its door: "{sign}"')
    people = state.people_seen.get(mid, [])
    if people:
        tags.append(", ".join(p.split(" (")[0] for p in people[:PEOPLE_NAMED]))
    return f"map {mid}" + (f" ({'; '.join(tags)})" if tags else "")


def note_visit(state, mid: int, n: int) -> None:
    if not state.visits or state.visits[-1][0] != mid:
        state.visits.append([mid, n])
        del state.visits[:-VISITS_KEPT]


def entered_since(state, n: int) -> Counter:
    """Maps entered after decision `n` (how often)."""
    return Counter(mid for mid, at in state.visits if at > n)


def trail(state, shown: int) -> str:
    """The last `shown` map visits in order, and the maps entered most often."""
    if not state.visits:
        return ""
    steps = [f"#{at} {name(state, mid)}" for mid, at in state.visits[-shown:]]
    counts = Counter(mid for mid, _ in state.visits)
    most = ", ".join(f"map {mid} x{k}" for mid, k in counts.most_common(4) if k > 1)
    return ("Where you have been (map entries, oldest first):\n" + " -> ".join(steps)
            + (f"\nEntered most often: {most}" if most else ""))
