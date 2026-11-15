"""ROM profile (A8): the one table of RAM addresses the game-facing code may read.

Only the values allowed by the observation policy (DESIGN_AMENDMENTS A2) live here.
Reads are enabled only when the ROM's SHA-1 is known; otherwise readers return
`unavailable`. Addresses are verified in docs/ROM_PROFILE.md.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pokemon_agent.runner import Runner

KNOWN_ROMS = {"d7037c83e1ae5b39bde3c30787637ba1d4c48ce2": "Pokemon Blue (USA, Europe)"}

TILE_MAP = 0xC3A0  # wTileMap, 20x18 tiles
TILE_MAP_SIZE = 360
CUR_MAP = 0xD35E  # wCurMap
Y_COORD = 0xD361  # wYCoord
X_COORD = 0xD362  # wXCoord
IN_BATTLE = 0xD057  # wIsInBattle
FACING = 0xC109  # wSpritePlayerStateData1FacingDirection
PARTY_COUNT = 0xD163  # wPartyCount (A2 party summary; the rest of the summary arrives in M07)
# A11 (owner-approved 2026-11-14): what is on screen, for visible cells only
TILESET_COLLISION_PTR = 0xD530  # wTilesetCollisionPtr: 0xFF-terminated list of walkable tile ids (ROM bank 0)
NUM_WARPS = 0xD3AE  # wNumberOfWarps
WARP_ENTRIES = 0xD3AF  # wWarpEntries: 4 bytes each (y, x, dest warp, dest map); destinations are never read
OAM = 0xFE00  # sprite attribute table: 40 x (y+16, x+8, tile, flags)
MAX_COLLISION_IDS = 64
# Own party (A2 party summary, M07)
PARTY_MONS = 0xD16B  # wPartyMons: 6 x 44 bytes
PARTY_MON_SIZE = 44
PARTY_NICKS = 0xD2B5  # wPartyMonNicks: 6 x 11 bytes
MOVE_NAMES_ROM = 0xB0000  # ROM offset of MoveNames (bank 0x2C): the names the game prints, 0x50-terminated
STATUS_NAMES = ((0x40, "PAR"), (0x20, "FRZ"), (0x10, "BRN"), (0x08, "PSN"), (0x07, "SLP"))

FACING_NAMES = {0x0: "down", 0x4: "up", 0x8: "left", 0xC: "right"}
BATTLE_NAMES = {0x00: "none", 0x01: "wild", 0x02: "trainer"}


@dataclass(frozen=True)
class Nav:
    status: str  # "current" | "unavailable"
    map_id: int | None = None  # opaque key, never a name
    x: int | None = None
    y: int | None = None
    facing: str | None = None  # up/down/left/right, or "unknown"
    in_battle: str | None = None  # none/wild/trainer, or "unknown"


UNAVAILABLE = Nav(status="unavailable")


def is_known(runner: Runner) -> bool:
    return runner.rom_sha1 in KNOWN_ROMS


def read_nav(runner: Runner) -> Nav:
    """Position, facing and battle flag between commands; `unavailable` on an unknown ROM.

    `transitional` is not decided here: it needs frame evidence (see step outcomes, M03a).
    """
    if not is_known(runner):
        return UNAVAILABLE
    return Nav(
        status="current",
        map_id=runner.read_bytes(CUR_MAP)[0],
        x=runner.read_bytes(X_COORD)[0],
        y=runner.read_bytes(Y_COORD)[0],
        facing=FACING_NAMES.get(runner.read_bytes(FACING)[0], "unknown"),
        in_battle=BATTLE_NAMES.get(runner.read_bytes(IN_BATTLE)[0], "unknown"),
    )


def read_tile_map(runner: Runner) -> bytes | None:
    """The on-screen tile buffer (A1), or None on an unknown ROM."""
    if not is_known(runner):
        return None
    return runner.read_bytes(TILE_MAP, TILE_MAP_SIZE)


def read_party_count(runner: Runner) -> int | None:
    """Number of Pokémon in the party (A2), or None on an unknown ROM."""
    if not is_known(runner):
        return None
    return runner.read_bytes(PARTY_COUNT)[0]


def read_walkable_tiles(runner: Runner) -> frozenset[int] | None:
    """Tile ids the current tileset lets the player walk on (A11)."""
    if not is_known(runner):
        return None
    lo, hi = runner.read_bytes(TILESET_COLLISION_PTR, 2)
    ptr, ids = lo | hi << 8, []
    for b in runner.read_bytes(ptr, MAX_COLLISION_IDS):
        if b == 0xFF:
            break
        ids.append(b)
    return frozenset(ids)


def read_exit_cells(runner: Runner) -> list[tuple[int, int]] | None:
    """(x, y) of every exit/door on the current map (A11: positions only, never destinations)."""
    if not is_known(runner):
        return None
    n = min(runner.read_bytes(NUM_WARPS)[0], 32)
    raw = runner.read_bytes(WARP_ENTRIES, 4 * n) if n else b""
    return [(raw[4 * i + 1], raw[4 * i]) for i in range(n)]


def read_sprite_pixels(runner: Runner) -> list[tuple[int, int]] | None:
    """Screen pixel (x, y) of each visible 8x8 sprite (A11: what is drawn on screen)."""
    if not is_known(runner):
        return None
    raw = runner.read_bytes(OAM, 160)
    return [(raw[i + 1] - 8, raw[i] - 16) for i in range(0, 160, 4) if 0 < raw[i] < 160 and 0 < raw[i + 1] < 168]


@dataclass(frozen=True)
class PartyMon:
    name: str  # nickname as shown in game (the species name unless renamed)
    level: int
    hp: int
    max_hp: int
    status: str  # OK / PAR / FRZ / BRN / PSN / SLP
    moves: tuple[tuple[str, int], ...]  # (move name, PP left)

    def line(self) -> str:
        moves = ", ".join(f"{m} {pp}pp" for m, pp in self.moves)
        return f"{self.name} L{self.level} HP {self.hp}/{self.max_hp} {self.status}; moves: {moves}"


_MOVE_NAMES: dict = {}


def move_names(runner: Runner) -> list[str]:
    """Move names by id-1, from the ROM's text table (what the game prints), cached per ROM."""
    if runner.rom_path not in _MOVE_NAMES:
        from pokemon_agent.screen import CHARMAP

        rom = Path(runner.rom_path).read_bytes()
        names, j = [], MOVE_NAMES_ROM
        for _ in range(165):
            k = rom.index(0x50, j)
            names.append("".join(CHARMAP.get(b, "?") for b in rom[j:k]))
            j = k + 1
        _MOVE_NAMES[runner.rom_path] = names
    return _MOVE_NAMES[runner.rom_path]


def read_party(runner: Runner) -> list[PartyMon] | None:
    """Own party (A2): name, level, HP, status, moves with PP. Never DVs, stat exp or OT data."""
    if not is_known(runner):
        return None
    from pokemon_agent.screen import CHARMAP

    count = min(runner.read_bytes(PARTY_COUNT)[0], 6)
    names = move_names(runner) if runner.rom_path else []
    out = []
    for i in range(count):
        m = runner.read_bytes(PARTY_MONS + i * PARTY_MON_SIZE, PARTY_MON_SIZE)
        nick = runner.read_bytes(PARTY_NICKS + i * 11, 11)
        name = "".join(CHARMAP.get(b, "?") for b in nick.split(b"\x50")[0])
        status = next((s for bit, s in STATUS_NAMES if m[4] & bit), "OK")
        moves = tuple((names[mid - 1] if 0 < mid <= len(names) else f"move {mid}", m[29 + k] & 0x3F)
                      for k, mid in enumerate(m[8:12]) if mid)
        out.append(PartyMon(name, m[33], m[1] << 8 | m[2], m[34] << 8 | m[35], status, moves))
    return out
