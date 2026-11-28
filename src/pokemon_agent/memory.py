"""Spatial memory (A5): what the agent has learned about each map from its own moves.

Facts come only from controller results and from screens seen (A11 cells, kept per map as
`seen`, so routes and the planner's sketch can use what scrolled off screen). Map ids are opaque keys. A failed move is
counted, never a permanent wall. A 1-tile move is assumed walkable both ways; a
longer move (ledge) and any warp are one-way until the reverse is traversed.
"""

from __future__ import annotations

import heapq
from collections import Counter, deque
from dataclasses import dataclass, field

from pokemon_agent.screen_map import SOLID, ground, jump

DELTAS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}
PAINTED = {"POKé": "a Pokémon Center", "MART": "a Poké Mart"}  # what anyone reading the word knows it to be (D-110)
BLOCKED_AVOID = 2  # BFS avoids an edge after this many failed attempts (it stays retryable)
ROUTE_WINDOW = (10, 9)  # route(): never-seen cells allowed this far from the player (2x the 10x9-cell screen)

Cell = tuple[int, int]


@dataclass
class MapMemory:
    visited: set[Cell] = field(default_factory=set)
    edges: dict[tuple[int, int, str], Cell] = field(default_factory=dict)  # (x, y, dir) -> landing cell
    blocked: Counter = field(default_factory=Counter)  # (x, y, dir) -> failed attempts
    warps: dict[tuple[int, int, str], tuple[int, int, int]] = field(default_factory=dict)  # -> (map, x, y)
    arrivals: int = 0  # times this map was entered through a warp
    seen: dict[Cell, str] = field(default_factory=dict)  # every cell ever on screen: "." walkable, "#" blocked, "D" exit
    limits: dict[str, int] = field(default_factory=dict)  # "down": last row, "right": last column, once crossed
    unreached: Counter = field(default_factory=Counter)  # cell -> GO attempts that found no way there (since arriving)
    walls: set = field(default_factory=set)  # (x, y, dir) moves seen to be impossible (screen tile pairs, D-103)
    labels: dict = field(default_factory=dict)  # door cell -> word painted beside it on screen ("POKé", "MART"; D-110)

    def inside(self, c: Cell) -> bool:
        """On this map as far as known: x, y >= 0 and not past a bottom/right edge learned by crossing it."""
        return min(c) >= 0 and c[1] <= self.limits.get("down", c[1]) and c[0] <= self.limits.get("right", c[0])

    def set_limit(self, side: str, value: int) -> None:
        """The map ends at row/column `value` on that side: forget cells more than one past it (the screen showed the
        next map there, which is not part of this one); the first cell past it stays, as the way to the next area."""
        self.limits[side] = value
        axis = 1 if side == "down" else 0
        for c in [c for c in self.seen if c[axis] > value + 1]:
            del self.seen[c]

    def avoided(self) -> set[tuple[int, int, str]]:
        """Moves (x, y, dir) that failed BLOCKED_AVOID times: routes on the screen map go around them (a cave's
        raised floor looks walkable from below but cannot be stepped onto, TEST-FREE3 Mt. Moon)."""
        return {k for k, n in self.blocked.items() if n >= BLOCKED_AVOID}

    def neighbours(self, cell: Cell):
        """Moves BFS may use: confirmed edges, and reverses of confirmed 1-tile moves."""
        x, y = cell
        for d in DELTAS:
            key = (x, y, d)
            if self.blocked[key] >= BLOCKED_AVOID:
                continue
            if key in self.edges:
                yield d, self.edges[key]
                continue
            dx, dy = DELTAS[d]
            back = (x + dx, y + dy, OPPOSITE[d])
            if self.edges.get(back) == cell:
                yield d, (x + dx, y + dy)

    def unseen_edge(self, start: Cell, direction: str, live: dict | None = None) -> Cell | None:
        """Nearest remembered walkable cell on this map, reachable from `start` over remembered ground, whose
        neighbour `direction` was never seen: where to walk to see more that way. `live` (the screen) overrides."""
        cells = dict(self.seen) | (live or {})
        dx, dy = DELTAS[direction]
        dist, queue = {start}, deque([start])
        while queue:
            cell = queue.popleft()
            if cell != start and (cell[0] + dx, cell[1] + dy) not in cells:
                return cell
            for ddx, ddy in DELTAS.values():
                n = (cell[0] + ddx, cell[1] + ddy)
                if n not in dist and cells.get(n) == "." and self.inside(n):  # past an edge is the next area
                    dist.add(n)
                    queue.append(n)
        return None

    def ways_off(self) -> dict[str, list[Cell]]:
        """Remembered walkable cells just past this map's edges: ways to the next area. Coordinates below 0 are always
        off the map; the bottom and right edges are known once crossed (`limits`)."""
        reach, queue = set(self.visited), deque(self.visited)  # only ground a walk from here could reach counts:
        while queue:  # the border drawn past the map's edge can look walkable but is cut off by trees
            x, y = queue.popleft()
            if not self.inside((x, y)):
                continue  # one cell into the next area is enough
            for dx, dy in DELTAS.values():
                n = (x + dx, y + dy)
                if n not in reach and self.seen.get(n) == "." and min(n) >= -1:  # (seen keeps one cell past an edge)
                    reach.add(n)
                    queue.append(n)
        down, right = self.limits.get("down"), self.limits.get("right")
        out = {"up": sorted(c for c in reach if c[1] == -1 and c[0] >= 0),
               "left": sorted(c for c in reach if c[0] == -1 and c[1] >= 0),
               "down": sorted(c for c in reach if down is not None and c[1] == down + 1),
               "right": sorted(c for c in reach if right is not None and c[0] == right + 1)}
        return {d: cells for d, cells in out.items() if cells}

    def unexplored(self, shown: int = 4) -> list[tuple[int, int, int, int]]:
        """Where unseen ground borders what was seen: walkable cells on this map with a never-seen neighbour, grouped
        into 8x8 blocks, largest first, as (x0, y0, x1, y1) ranges."""
        blocks: dict = {}
        for c, ch in self.seen.items():
            if ch == "." and self.inside(c) and any((c[0] + dx, c[1] + dy) not in self.seen for dx, dy in DELTAS.values()):
                blocks.setdefault((c[0] // 8, c[1] // 8), []).append(c)
        groups = sorted(blocks.values(), key=len, reverse=True)[:shown]
        return [(min(x for x, _ in g), min(y for _, y in g), max(x for x, _ in g), max(y for _, y in g)) for g in groups]

    def fully_seen(self) -> bool:
        """Every remembered walkable cell has all its neighbours seen: nothing on this map is left to look at."""
        return bool(self.seen) and all((c[0] + dx, c[1] + dy) in self.seen
                                       for c, ch in self.seen.items() if ch == "." for dx, dy in DELTAS.values())

    def tried(self, x: int, y: int, d: str) -> bool:
        """Known either way: moved, warped or failed from here, or arrived here from that side."""
        key = (x, y, d)
        if key in self.edges or key in self.warps or self.blocked[key] > 0:
            return True
        dx, dy = DELTAS[d]
        return self.edges.get((x + dx, y + dy, OPPOSITE[d])) == (x, y)


@dataclass(frozen=True)
class Lead:
    map_id: int
    cell: Cell
    direction: str


class SpatialMemory:
    def __init__(self):
        self.maps: dict[int, MapMemory] = {}

    def map(self, map_id: int) -> MapMemory:
        return self.maps.setdefault(map_id, MapMemory())

    def mirror_edges(self) -> None:
        """Every map edge crossed one way is a known exit the other way too (Gen 1 map connections are two-way):
        up from Pallet Town's row 0 onto Route 1 (10,35) means Route 1 (10,35) going down leads to Pallet Town.
        A door or stairs is not mirrored (its way back is somewhere else)."""
        back = {"up": "down", "down": "up", "left": "right", "right": "left"}
        for mid, m in list(self.maps.items()):
            for (x, y, d), (to, tx, ty) in list(m.warps.items()):
                if {"down": ty == 0, "right": tx == 0, "up": y == 0, "left": x == 0}[d] and to != mid:
                    self.map(to).warps.setdefault((tx, ty, back[d]), (mid, x, y))

    def record_step(self, direction: str, result) -> None:
        """Update from one controller.step ActionResult (before/after observations)."""
        if result.before is None or result.after is None:
            return
        b, a = result.before.nav, result.after.nav
        if b.status != "current" or a.status != "current":
            return
        self.note_screen(a.map_id, getattr(result.after, "screen_map", None))
        m = self.map(b.map_id)
        m.visited.add((b.x, b.y))
        key = (b.x, b.y, direction)
        alive = [p for p in getattr(result.before, "party", ()) if p.level > 0]
        if a.map_id != b.map_id and alive and all(p.hp == 0 for p in alive):
            # a blackout, not an exit: RUN011 #7745, poison fainted the last Pokémon while walking in Mt. Moon and
            # the next step press landed in Viridian, so (14,32) "led" to VIRIDIAN CITY's Center door (D-113)
            self.map(a.map_id).visited.add((a.x, a.y))
            self.map(a.map_id).arrivals += 1
            return
        if a.map_id != b.map_id:
            m.warps[key] = (a.map_id, a.x, a.y)
            self.map(a.map_id).visited.add((a.x, a.y))
            self.map(a.map_id).arrivals += 1
            self.map(a.map_id).unreached.clear()  # a new visit: the ground may have opened up (cut, a person moved)
            # walking across a map's edge (not a door) shows where the maps end: down from the last row lands on the
            # next map's top row, up from row 0 lands on the next map's last row (and the same for left/right)
            if direction == "down" and a.y == 0:
                m.set_limit("down", b.y)
            elif direction == "right" and a.x == 0:
                m.set_limit("right", b.x)
            elif direction == "up" and b.y == 0:
                self.map(a.map_id).set_limit("down", a.y)
            elif direction == "left" and b.x == 0:
                self.map(a.map_id).set_limit("right", a.x)
            self.mirror_edges()
        elif (a.x, a.y) != (b.x, b.y):
            m.edges[key] = (a.x, a.y)
            m.blocked.pop(key, None)
            m.visited.add((a.x, a.y))
        elif result.reason == "no_progress":  # possible blockage, facing the same way
            m.blocked[key] += 1

    def note_position(self, nav, smap=None) -> None:
        if nav.status == "current":
            self.map(nav.map_id).visited.add((nav.x, nav.y))
            self.note_screen(nav.map_id, smap)

    def note_screen(self, map_id: int, smap) -> None:
        """Remember what a screen map showed (A11 cells; people move, so their cell counts as walkable)."""
        if smap is not None:
            m = self.map(map_id)
            down, right = m.limits.get("down"), m.limits.get("right")
            m.seen.update({c: "." if ch == "P" else ch for c, ch in smap.cells.items()
                           if (down is None or c[1] <= down + 1) and (right is None or c[0] <= right + 1)})
            m.walls |= getattr(smap, "walls", frozenset())
            m.labels.update(getattr(smap, "labels", {}))

    def seen_path(self, map_id: int, start: Cell, goal: Cell, live: dict | None = None) -> list[str] | None:
        """Directions over remembered walkable cells (exits only as the goal); `live` cells (the current
        screen, where people block) override memory."""
        cells = dict(self.map(map_id).seen) | (live or {})
        prev = {start: None}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            if cell == goal:
                out = []
                while prev[cell] is not None:
                    cell, d = prev[cell]
                    out.append(d)
                return out[::-1]
            for d, (dx, dy) in DELTAS.items():
                n = (cell[0] + dx, cell[1] + dy)
                if n not in prev and (cells.get(n) == "." or n == goal and cells.get(n) == "D"):
                    prev[n] = (cell, d)
                    queue.append(n)
        return None

    def route(self, map_id: int, start: Cell, goal: Cell, live: dict | None = None,
              surfing: bool = False) -> list[str] | None:
        """Directions to `goal`, planned before moving: over cells seen anywhere on this map (`live` = the current
        screen, where people block), avoiding doors (except the goal) and moves that failed BLOCKED_AVOID times;
        down a ledge (one way, D-103) and, while `surfing`, over water;
        if none, through never-seen cells too, but only within ROUTE_WINDOW of `start` (2x the screen: a fence
        that bends off screen is walked round, a walk across unknown ground is not tried). None = unreachable."""
        m = self.map(map_id)
        cells = dict(m.seen) | (live or {})

        def search(unseen_ok: bool, bumps_ok: bool = False) -> list[str] | None:
            cost, prev, heap = {start: 0}, {start: None}, [(0, start)]
            while heap:
                c, cell = heapq.heappop(heap)
                if cell == goal:
                    out = []
                    while prev[cell] is not None:
                        cell, d = prev[cell]
                        out.append(d)
                    return out[::-1]
                if c > cost[cell]:
                    continue
                for d, (dx, dy) in DELTAS.items():
                    n = (cell[0] + dx, cell[1] + dy)
                    if m.blocked[(*cell, d)] >= BLOCKED_AVOID and not bumps_ok or (*cell, d) in m.walls:
                        continue
                    if (over := jump(cells, cell, d)) and ground(cells.get(over)):
                        n = over
                    ch = cells.get(n)
                    if n == goal:
                        step = 1 if ch is not None or unseen_ok else None
                        step = None if ch in ("P", "S") or ch in SOLID and not ground(ch, surfing) else step
                    elif ground(ch, surfing):
                        step = 1
                    elif ch is None and unseen_ok and m.inside(n) and abs(n[0] - start[0]) <= ROUTE_WINDOW[0] \
                            and abs(n[1] - start[1]) <= ROUTE_WINDOW[1]:
                        step = 3  # unseen: tried only when no seen route exists, and preferring seen cells
                    else:
                        step = None
                    if step is not None and c + step < cost.get(n, 1 << 30):
                        cost[n], prev[n] = c + step, (cell, d)
                        heapq.heappush(heap, (c + step, n))
            return None

        # last: through moves that only bumped (a bump can be input the game ignored, a person in the way); a step
        # that works clears the mark, a real wall fails again and the GO is refused after UNREACHED_REFUSE tries
        return search(False) or search(True) or search(False, bumps_ok=True)

    def sketch(self, map_id: int, here: Cell | None = None, radius: int = 12) -> str:
        """The remembered part of a map around `here` as text rows (? = never seen, @ = you)."""
        seen = self.map(map_id).seen
        if not seen:
            return ""
        xs = [c[0] for c in seen if here is None or abs(c[0] - here[0]) <= radius]
        ys = [c[1] for c in seen if here is None or abs(c[1] - here[1]) <= radius]
        if not xs or not ys:
            return ""
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        rows = [f"x {x0}..{x1} left to right, one character per cell"]
        for y in range(y0, y1 + 1):
            row = "".join("@" if (x, y) == here else seen.get((x, y), "?") for x in range(x0, x1 + 1))
            rows.append(f"y{y:>4} {row}")
        if labels := self.map(map_id).labels:
            rows.append("Words painted by doors: " + "; ".join(
                f'({x},{y}) "{w}" ({PAINTED.get(w, "a building")})' for (x, y), w in sorted(labels.items())))
        return "\n".join(rows)

    def path(self, map_id: int, start: Cell, goal: Cell) -> list[str] | None:
        """Directions from start to goal over known moves, or None."""
        m = self.maps.get(map_id)
        if m is None:
            return None
        prev: dict[Cell, tuple[Cell, str] | None] = {start: None}
        queue = deque([start])
        while queue:
            cell = queue.popleft()
            if cell == goal:
                out = []
                while prev[cell] is not None:
                    cell, d = prev[cell][0], prev[cell][1]
                    out.append(d)
                return out[::-1]
            for d, n in m.neighbours(cell):
                if n not in prev:
                    prev[n] = (cell, d)
                    queue.append(n)
        return None

    def reachable(self, map_id: int, start: Cell) -> dict[Cell, int]:
        m = self.maps.get(map_id)
        if m is None:
            return {}
        dist, queue = {start: 0}, deque([start])
        while queue:
            cell = queue.popleft()
            for _, n in m.neighbours(cell):
                if n not in dist:
                    dist[n] = dist[cell] + 1
                    queue.append(n)
        return dist

    def leads(self, map_id: int, start: Cell) -> list[Lead]:
        """Untried (cell, direction) pairs at reachable cells, nearest first."""
        m = self.maps.get(map_id)
        if m is None:
            return []
        dist = self.reachable(map_id, start)
        out = [Lead(map_id, c, d) for c in dist for d in DELTAS if not m.tried(c[0], c[1], d)]
        return sorted(out, key=lambda lead: (dist[lead.cell], lead.cell, lead.direction))

    def frontier(self, map_id: int, start: Cell, direction: str) -> Lead | None:
        """Next lead when exploring `direction`: at the cells furthest that way, any untried edge
        except the one pointing back (so exploring slides along walls, e.g. to find a door).
        Prefers edges pointing `direction`, then the nearest cell."""
        dx, dy = DELTAS[direction]
        candidates = [ld for ld in self.leads(map_id, start) if ld.direction != OPPOSITE[direction]]
        if not candidates:
            return None
        dist = self.reachable(map_id, start)
        return max(candidates, key=lambda ld: (ld.cell[0] * dx + ld.cell[1] * dy,
                                               ld.direction == direction, -dist[ld.cell]))

    def ascii(self, map_id: int, here: Cell | None = None) -> str:
        """Known part of a map: @ you, . visited, W warp start, ? open lead, # blocked tried."""
        m = self.maps.get(map_id)
        if not m or not m.visited:
            return "(nothing known)"
        cells = set(m.visited)
        xs, ys = [c[0] for c in cells], [c[1] for c in cells]
        open_cells = {ld.cell for ld in self.leads(map_id, here)} if here else set()
        warp_cells = {(k[0], k[1]) for k in m.warps}
        blocked_cells = {(k[0], k[1]) for k, v in m.blocked.items() if v}
        rows = []
        for y in range(min(ys), max(ys) + 1):
            row = []
            for x in range(min(xs), max(xs) + 1):
                c = (x, y)
                ch = " "
                if c in cells:
                    ch = "W" if c in warp_cells else "?" if c in open_cells else "#" if c in blocked_cells else "."
                if c == here:
                    ch = "@"
                row.append(ch)
            rows.append("".join(row).rstrip())
        return f"origin x={min(xs)} y={min(ys)}\n" + "\n".join(rows)

    def unused_doors(self, map_id: int) -> list[Cell]:
        """Door/exit cells seen on `map_id` that no warp of ours used: not one we went through, not one we came out
        of (landing cells of warps into this map), and not the other half of a two-tile doormat next to those."""
        m = self.maps.get(map_id)
        if m is None:
            return []
        used = {c for x, y, d in m.warps for c in ((x, y), (x + DELTAS[d][0], y + DELTAS[d][1]))}
        used |= {(tx, ty) for other in self.maps.values() for to, tx, ty in other.warps.values() if to == map_id}
        near = {(x + dx, y + dy) for x, y in used for dx, dy in ((0, 0), *DELTAS.values())}
        return sorted(c for c, ch in m.seen.items() if ch == "D" and c not in near and min(c) >= 0)

    def to_dict(self) -> dict:
        return {str(mid): {"visited": sorted(m.visited),
                           "edges": [[*k, *v] for k, v in m.edges.items()],
                           "blocked": [[*k, n] for k, n in m.blocked.items() if n],
                           "warps": [[*k, *v] for k, v in m.warps.items()],
                           "arrivals": m.arrivals,
                           "seen": [[*c, ch] for c, ch in m.seen.items()], "limits": dict(m.limits),
                           "unreached": [[*c, n] for c, n in m.unreached.items() if n],
                           "walls": sorted(m.walls),
                           "labels": [[*c, t] for c, t in m.labels.items()]}
                for mid, m in self.maps.items()}

    @classmethod
    def from_dict(cls, data: dict) -> SpatialMemory:
        mem = cls()
        for mid, d in data.items():
            m = mem.map(int(mid))
            m.visited = {tuple(c) for c in d["visited"]}
            m.edges = {(x, y, dr): (nx, ny) for x, y, dr, nx, ny in d["edges"]}
            m.blocked = Counter({(x, y, dr): n for x, y, dr, n in d["blocked"]})
            m.warps = {(x, y, dr): (tm, tx, ty) for x, y, dr, tm, tx, ty in d["warps"]}
            m.arrivals = d.get("arrivals", 0)
            m.seen = {(x, y): ch for x, y, ch in d.get("seen", [])}
            m.limits = dict(d.get("limits", {}))
            m.unreached = Counter({(x, y): n for x, y, n in d.get("unreached", [])})
            m.walls = {tuple(w) for w in d.get("walls", [])}
            m.labels = {(x, y): t for x, y, t in d.get("labels", [])}
        mem.mirror_edges()  # checkpoints from before D-068 learned edges one way only
        return mem
