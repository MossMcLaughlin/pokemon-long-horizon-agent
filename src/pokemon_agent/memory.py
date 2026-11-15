"""Spatial memory (A5): what the agent has learned about each map from its own moves.

Facts come only from controller results. Map ids are opaque keys. A failed move is
counted, never a permanent wall. A 1-tile move is assumed walkable both ways; a
longer move (ledge) and any warp are one-way until the reverse is traversed.
"""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass, field

DELTAS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}
BLOCKED_AVOID = 2  # BFS avoids an edge after this many failed attempts (it stays retryable)

Cell = tuple[int, int]


@dataclass
class MapMemory:
    visited: set[Cell] = field(default_factory=set)
    edges: dict[tuple[int, int, str], Cell] = field(default_factory=dict)  # (x, y, dir) -> landing cell
    blocked: Counter = field(default_factory=Counter)  # (x, y, dir) -> failed attempts
    warps: dict[tuple[int, int, str], tuple[int, int, int]] = field(default_factory=dict)  # -> (map, x, y)
    arrivals: int = 0  # times this map was entered through a warp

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

    def record_step(self, direction: str, result) -> None:
        """Update from one controller.step ActionResult (before/after observations)."""
        if result.before is None or result.after is None:
            return
        b, a = result.before.nav, result.after.nav
        if b.status != "current" or a.status != "current":
            return
        m = self.map(b.map_id)
        m.visited.add((b.x, b.y))
        key = (b.x, b.y, direction)
        if a.map_id != b.map_id:
            m.warps[key] = (a.map_id, a.x, a.y)
            self.map(a.map_id).visited.add((a.x, a.y))
            self.map(a.map_id).arrivals += 1
        elif (a.x, a.y) != (b.x, b.y):
            m.edges[key] = (a.x, a.y)
            m.blocked.pop(key, None)
            m.visited.add((a.x, a.y))
        elif result.reason == "no_progress":  # possible blockage, facing the same way
            m.blocked[key] += 1

    def note_position(self, nav) -> None:
        if nav.status == "current":
            self.map(nav.map_id).visited.add((nav.x, nav.y))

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

    def toward(self, map_id: int, start: Cell, goal: Cell) -> Lead | None:
        """Untried edge whose far side is nearest to `goal` (then nearest to reach): the next
        thing to try when walking to a cell no known path reaches."""
        dist = self.reachable(map_id, start)

        def score(ld: Lead):
            nx, ny = ld.cell[0] + DELTAS[ld.direction][0], ld.cell[1] + DELTAS[ld.direction][1]
            return abs(nx - goal[0]) + abs(ny - goal[1]), dist[ld.cell]

        leads = self.leads(map_id, start)
        return min(leads, key=score) if leads else None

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

    def to_dict(self) -> dict:
        return {str(mid): {"visited": sorted(m.visited),
                           "edges": [[*k, *v] for k, v in m.edges.items()],
                           "blocked": [[*k, n] for k, n in m.blocked.items() if n],
                           "warps": [[*k, *v] for k, v in m.warps.items()],
                           "arrivals": m.arrivals}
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
        return mem
