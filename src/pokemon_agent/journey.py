"""Where the agent has been: a name for each map from facts a player would know, and the trail of map visits.

Names come only from what the agent saw or did: the building it started in is "your home" (indoor maps linked to
the start map by doors, without going outside), the sign read next to a building's door ("RED's house"), the
people and objects met inside, and the Town Map location (A13). The trail lists every map entered, in order, so
walking in and out of the same houses shows as a pattern. Nothing here says where to go.
"""

from __future__ import annotations

from collections import Counter

from pokemon_agent.memory import DELTAS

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


def door_sign(state, mid: int) -> str:
    """The text of a sign read beside the outdoor door that leads into `mid` (signs usually name the building)."""
    for outer, m in list(state.memory.maps.items()):
        signs = state.sign_texts.get(outer, {})
        for (x, y, d), (to, _, _) in m.warps.items():
            if to != mid or not signs:
                continue
            door = (x + DELTAS[d][0], y + DELTAS[d][1])
            near = [(abs(int(k.split(",")[0]) - door[0]) + abs(int(k.split(",")[1]) - door[1]), t)
                    for k, t in signs.items()]
            near = [t for dist, t in sorted(near) if dist <= 3]
            if near:
                return near[0].split(" / ")[0]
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
