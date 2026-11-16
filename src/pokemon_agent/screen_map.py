"""What is on screen in the overworld, per visible map cell (A11, owner-approved 2026-11-14).

The screen shows 10×9 map cells of 16×16 pixels; the player always stands in the cell whose
top-left pixel is (64, 64), i.e. tile-buffer column 8, row 8. A cell is walkable if its
bottom-left tile is in the tileset's walkable list (how the game decides). Exits come from
the current map's warp table (positions only), people from the sprite table. Only visible
cells are ever described.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

DX = range(-4, 6)
DY = range(-4, 5)
STEPS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}


@dataclass(frozen=True)
class ScreenMap:
    x: int
    y: int
    cells: dict  # (cx, cy) -> "." walkable | "#" blocked | "D" exit/door | "S" sign | "P" person
    looks: dict = field(default_factory=dict)  # person cell -> "appearance, facing direction"

    def walkable(self, cell) -> bool:
        return self.cells.get(cell) in (".", "D")

    def path(self, goal, avoid_doors: bool = False) -> list[str] | None:
        """Directions over visible walkable cells (people block) from the player to `goal`.
        With `avoid_doors`, the route never steps on an exit (except the goal)."""
        start = (self.x, self.y)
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
            for d, (dx, dy) in STEPS.items():
                n = (cell[0] + dx, cell[1] + dy)
                ok = self.walkable(n) and not (avoid_doors and self.cells[n] == "D")
                if n not in prev and (ok or n == goal and n in self.cells and self.cells[n] != "#"):
                    prev[n] = (cell, d)
                    queue.append(n)
        return None

    def toward(self, goal) -> list[str] | None:
        """Route to the reachable visible cell nearest to `goal` (when the goal itself has no visible
        route, e.g. the way in is off screen); None if no reachable cell is nearer than here."""
        here_d = abs(self.x - goal[0]) + abs(self.y - goal[1])
        best = None
        for c in self.cells:
            if self.cells[c] == "." and c != (self.x, self.y):  # never a door: it would leave the map
                d = abs(c[0] - goal[0]) + abs(c[1] - goal[1])
                if d < here_d and (best is None or d < best[0]):
                    route = self.path(c, avoid_doors=True)
                    if route:
                        best = (d, route)
        return best[1] if best else None

    def furthest(self, direction: str) -> list[str] | None:
        """Route (avoiding doors) to the reachable visible cell furthest `direction` from here,
        nearest first among equals; None if no reachable cell lies further that way."""
        dx, dy = STEPS[direction]
        here = self.x * dx + self.y * dy
        best = None
        for c, ch in self.cells.items():
            if ch == "." and c[0] * dx + c[1] * dy > here:
                route = self.path(c, avoid_doors=True)
                if route:
                    key = (c[0] * dx + c[1] * dy, -len(route))
                    if best is None or key > best[0]:
                        best = (key, route)
        return best[1] if best else None

    def open_edge(self, direction: str, seen=()) -> bool:
        """Reachable walkable ground on the screen's last row/column that way, with a never-seen cell beyond it:
        there is more to see by going there. False when everything that way is known (e.g. a small room)."""
        dx, dy = STEPS[direction]
        edge = {(0, -1): self.y + DY[0], (0, 1): self.y + DY[-1], (-1, 0): self.x + DX[0], (1, 0): self.x + DX[-1]}[(dx, dy)]
        axis = 0 if dx else 1
        return any(c[axis] == edge and ch == "." and (c[0] + dx, c[1] + dy) not in seen
                   and self.path(c, avoid_doors=True) is not None for c, ch in self.cells.items())

    def off_map(self, direction: str) -> list[tuple[int, int]]:
        """Reachable walkable cells just past this map's top (up) or left (left) edge, i.e. in the next area.
        Coordinates below 0 are always off the current map; the bottom/right edges are not known."""
        axis = {"up": 1, "left": 0}.get(direction)
        if axis is None:
            return []
        return sorted(c for c, ch in self.cells.items()
                      if c[axis] == -1 and ch == "." and self.path(c, avoid_doors=True) is not None)

    def people(self) -> list[tuple[int, int]]:
        return sorted(c for c, ch in self.cells.items() if ch == "P")

    def signs(self) -> list[tuple[int, int]]:
        return sorted(c for c, ch in self.cells.items() if ch == "S")

    def doors(self) -> list[tuple[int, int]]:
        return sorted(c for c, ch in self.cells.items() if ch == "D")

    def text(self) -> str:
        xs = [self.x + dx for dx in DX]
        lines = ["      " + "".join(f"{x:>3}" for x in xs)]
        for dy in DY:
            cy = self.y + dy
            row = "".join(f"{'@' if (x, cy) == (self.x, self.y) else self.cells[(x, cy)]:>3}" for x in xs)
            lines.append(f"y{cy:>4}:{row}")
        return "\n".join(lines)


def build(tiles: bytes, walkable_ids, exits, people, x: int, y: int, signs=()) -> ScreenMap:
    """`people`: (screen x, screen y, appearance, facing) per drawn sprite (rom_profile.read_people);
    `signs`: map cells of signs and readable objects (rom_profile.read_sign_cells)."""
    cells = {}
    for dy in DY:
        for dx in DX:
            tile = tiles[(9 + 2 * dy) * 20 + 8 + 2 * dx]  # bottom-left tile of the cell
            cells[(x + dx, y + dy)] = "." if tile in walkable_ids else "#"
    for c in exits:
        if c in cells:
            cells[c] = "D"
    for c in signs:
        if c in cells:
            cells[c] = "S"
    looks = {}
    for px, py, look, facing in people:  # sprites are drawn 4 px above their cell
        c = (x + (px - 64) // 16, y + (py + 4 - 64) // 16)
        if c in cells and c != (x, y):
            cells[c] = "P"
            looks[c] = f"{look}, facing {facing}"
    return ScreenMap(x, y, cells, looks)
