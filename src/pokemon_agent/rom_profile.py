"""ROM profile (A8): the one table of RAM addresses the game-facing code may read.

Only the values allowed by the observation policy (docs/TECHNICAL_OVERVIEW.md, 3.2) live here.
Reads are enabled only when the ROM's SHA-1 is known; otherwise readers return
`unavailable`. Addresses are verified on the real ROM in tests/test_rom_profile_rom.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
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
NUM_SIGNS = 0xD4B0  # wNumSigns
SIGN_COORDS = 0xD4B1  # wSignCoords: (y, x) per sign; the sign's text id is never read
MAX_SIGNS = 16
WARP_ENTRIES = 0xD3AF  # wWarpEntries: 4 bytes each (y, x, dest warp, dest map); destinations are never read
SPRITE_STATE = 0xC100  # wSpriteStateData1: 16 x 16 bytes; 0 picture id, 2 image (0xFF = not drawn), 4 screen y, 6 x, 9 facing
TOWN_MAP_EXTERNAL = 0x71313  # ROM ExternalMapEntries: per outdoor map id, (y << 4 | x, name pointer)
TOWN_MAP_INTERNAL = 0x71382  # ROM InternalMapEntries: (first map id after the range, y << 4 | x, name pointer), 0xFF ends
TOWN_MAP_OUTDOOR = 0x25  # outdoor map ids 0..0x24 have external entries
TOWN_MAP_BANK = 0x1C
MAX_COLLISION_IDS = 64
TILESETS_ROM = 0xC7BE  # ROM Tilesets headers (bank 3): 12 bytes each; bytes 5-6 collision pointer, byte 10 grass tile
TILESET_COUNT, TILESET_SIZE = 24, 12
# D-103 terrain on screen (like the grass tile): ROM tables and the tile ids the game's own code compares against
WATER_TILESETS_ROM = 0xE8E0  # WaterTilesets (bank 3): tilesets where SURF works, 0xFF-terminated
WATER_TILES = (0x14, 0x32, 0x48)  # water, and the two shore tiles SURF also crosses (IsNextTileShoreOrWater, 0xE8D0)
SHIP_PORT_TILESET = 0x0E  # Vermilion dock: there 0x32 is the gangway, not water
CUT_TREE_TILES = {0x00: 0x3D, 0x05: 0x50, 0x07: 0x50}  # tileset -> tree CUT clears (UsedCut, 0xEF65; DOJO = GYM graphics)
LEDGES_ROM = 0x1A6CF  # LedgeTiles (overworld tileset only): (facing, tile stood on, ledge tile, button) per row, 0xFF
LEDGE_BUTTONS = {0x80: "down", 0x40: "up", 0x20: "left", 0x10: "right"}
TILE_PAIRS_ROM = 0x0C7E  # TilePairCollisionsLand, then ...Water: (tileset, tile, tile) per row, 0xFF each; no step
# between two cells drawn with such a pair, either way (a cave's raised floor, the forest's edges)
# Own party (A2 party summary, M07)
PARTY_MONS = 0xD16B  # wPartyMons: 6 x 44 bytes
PARTY_MON_SIZE = 44
PARTY_NICKS = 0xD2B5  # wPartyMonNicks: 6 x 11 bytes
MOVE_NAMES_ROM = 0xB0000  # ROM offset of MoveNames (bank 0x2C): the names the game prints, 0x50-terminated
BAG_COUNT = 0xD31D  # wNumBagItems (A2 bag summary)
BAG_ITEMS = 0xD31E  # wBagItems: (item id, quantity) pairs, 0xFF ends; at most 20
MAX_BAG = 20
MONEY = 0xD347  # wPlayerMoney: 3 bytes BCD
ITEM_NAMES_ROM = 0x472B  # ROM offset of ItemNames (bank 1): ids 1..0x53, 0x50-terminated
ITEM_NAME_COUNT = 0x53
HM_FIRST, TM_FIRST = 0xC4, 0xC9  # machines are named HM01.., TM01.. by the game, not by the table
# A14 (owner-requested 2026-11-18): the Pokédex's caught marks, to tag the wild Pokémon on screen as caught before
POKEDEX_OWNED = 0xD2F7  # wPokedexOwned: 19 bytes, one bit per Pokédex number (bit 0 of byte 0 = No. 1)
MON_NAMES_ROM = 0x1C21E  # ROM MonsterNames: 190 x 10 bytes by internal species id, 0x50-padded
MON_NAME_COUNT, MON_NAME_LEN = 190, 10
DEX_ORDER_ROM = 0x41024  # ROM PokedexOrder: internal species id -> Pokédex number (0 = not a Pokémon)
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


@dataclass(frozen=True)
class Terrain:
    """Tile ids the current tileset draws special ground with, applied to visible cells only (D-087 grass, D-103)."""
    grass: int | None = None
    water: frozenset = frozenset()  # not walkable; SURF crosses it
    trees: frozenset = frozenset()  # small trees CUT clears
    ledges: tuple = ()  # (tile stood on, ledge tile, direction): the jump the game makes (other pairs: a wall)
    edges: frozenset = frozenset()  # (tile, tile) pairs no step crosses, both orders (walking)
    water_edges: frozenset = frozenset()  # ... while surfing
    lettering: tuple = ()  # (tile, text): words painted on building fronts, e.g. "POKé" by a Pokémon Center door (D-110)


# The town tileset (0) draws "POKé" (tiles 0x42 0x43) beside every Pokémon Center door and "MART" (0x44 0x45) beside
# every Poké Mart door: read from the tileset's graphics in VRAM, 2026-11-21 (D-110, owner-approved).
BUILDING_LETTERING = ((0x42, "POKé"), (0x43, "POKé"), (0x44, "MART"), (0x45, "MART"))


@lru_cache(maxsize=4)
def _terrain_tables(rom_path: str) -> dict[tuple[int, int], Terrain]:
    """Collision pointer -> Terrain, for every tileset (tilesets sharing a pointer share graphics too)."""
    rom = Path(rom_path).read_bytes()
    water_sets = set(rom[WATER_TILESETS_ROM:WATER_TILESETS_ROM + TILESET_COUNT].split(b"\xff")[0])
    ledges, i = {}, LEDGES_ROM
    while rom[i] != 0xFF:
        ledges[rom[i + 1], rom[i + 2]] = LEDGE_BUTTONS[rom[i + 3]]
        i += 4
    pairs, i = ({}, {}), TILE_PAIRS_ROM
    for table in pairs:
        while rom[i] != 0xFF:
            table.setdefault(rom[i], set()).update({(rom[i + 1], rom[i + 2]), (rom[i + 2], rom[i + 1])})
            i += 3
        i += 1
    out = {}
    for t in range(TILESET_COUNT):
        e = rom[TILESETS_ROM + t * TILESET_SIZE:TILESETS_ROM + (t + 1) * TILESET_SIZE]
        water = WATER_TILES[:1] if t == SHIP_PORT_TILESET else WATER_TILES
        out.setdefault((e[5], e[6]), Terrain(None if e[10] == 0xFF else e[10],
                                             frozenset(water if t in water_sets else ()),
                                             frozenset([CUT_TREE_TILES[t]] if t in CUT_TREE_TILES else ()),
                                             tuple((*k, v) for k, v in sorted(ledges.items())) if t == 0 else (),
                                             frozenset(pairs[0].get(t, ())), frozenset(pairs[1].get(t, ())),
                                             BUILDING_LETTERING if t == 0 else ()))
    return out


def read_terrain(runner: Runner) -> Terrain | None:
    """Special ground of the current tileset: the tileset is the one whose header in ROM has the walkable-list pointer
    A11 already reads. Decodes what is on screen; no new RAM read."""
    if not is_known(runner) or not runner.rom_path:
        return None
    lo, hi = runner.read_bytes(TILESET_COLLISION_PTR, 2)
    return _terrain_tables(str(runner.rom_path)).get((lo, hi))


def read_exit_cells(runner: Runner) -> list[tuple[int, int]] | None:
    """(x, y) of every exit/door on the current map (A11: positions only, never destinations)."""
    if not is_known(runner):
        return None
    n = min(runner.read_bytes(NUM_WARPS)[0], 32)
    raw = runner.read_bytes(WARP_ENTRIES, 4 * n) if n else b""
    return [(raw[4 * i + 1], raw[4 * i]) for i in range(n)]


def read_sign_cells(runner: Runner) -> list[tuple[int, int]] | None:
    """(x, y) of every sign or readable object on the current map (A13: positions only, shown when on screen)."""
    if not is_known(runner):
        return None
    n = min(runner.read_bytes(NUM_SIGNS)[0], MAX_SIGNS)
    raw = runner.read_bytes(SIGN_COORDS, 2 * n) if n else b""
    return [(raw[2 * i + 1], raw[2 * i]) for i in range(n)]


# Sprite picture ids (pokered SPRITE_* constants) as a player would describe what is drawn (A13). Characters a
# player recognises on sight get their name; everyone else is described by appearance.
PICTURES = {
    0x02: "rival (spiky-haired boy)", 0x03: "PROF.OAK (old man in lab coat)", 0x04: "young boy in cap",
    0x05: "Pokémon", 0x06: "trainer (woman)", 0x07: "trainer (man)", 0x08: "little girl", 0x09: "bird Pokémon",
    0x0A: "middle-aged man", 0x0B: "man in hat", 0x0C: "boy with glasses", 0x0D: "girl", 0x0E: "hiker",
    0x0F: "woman", 0x10: "gentleman", 0x11: "young woman", 0x12: "biker", 0x13: "sailor", 0x14: "cook",
    0x15: "shop clerk (sells items: talk to buy)", 0x16: "old man", 0x17: "man in suit", 0x18: "man in black with an R on his shirt",
    0x19: "woman in robes", 0x1A: "waiter", 0x1B: "office woman", 0x1C: "middle-aged woman",
    0x1D: "brown-haired girl", 0x1E: "man in cape", 0x1F: "scientist", 0x20: "scientist", 0x21: "rocker",
    0x22: "swimmer", 0x23: "worker", 0x24: "man in cap", 0x25: "old man", 0x26: "shop clerk (sells items: talk to buy)",
    0x27: "old fisherman", 0x28: "old woman", 0x29: "nurse", 0x2A: "receptionist", 0x2B: "old man in suit",
    0x2C: "office worker", 0x2D: "old man", 0x2E: "ship captain", 0x2F: "fisherman", 0x30: "ninja",
    0x31: "guard", 0x32: "guard", 0x33: "MOM", 0x34: "balding man", 0x35: "little boy", 0x36: "kid with a Game Boy",
    0x37: "kid with a Game Boy", 0x38: "fairy Pokémon", 0x39: "old woman", 0x3A: "muscle man", 0x3B: "woman",
    0x3C: "seal Pokémon", 0x3D: "item ball (Poké Ball)", 0x3E: "fossil", 0x3F: "boulder", 0x40: "paper",
    0x41: "red device on a table", 0x42: "clipboard", 0x43: "huge sleeping Pokémon", 0x44: "amber",
    0x45: "amber", 0x46: "sleeping man", 0x47: "sleeping man", 0x48: "sleeping man",
}


def read_people(runner: Runner) -> list[tuple[int, int, str, str]] | None:
    """(screen x, screen y, appearance, facing) of each drawn non-player sprite (A11 positions, A13 appearance).
    Sprites the game is not drawing (hidden people, image 0xFF) are left out."""
    if not is_known(runner):
        return None
    raw = runner.read_bytes(SPRITE_STATE, 256)
    out = []
    for i in range(1, 16):
        s = raw[16 * i:16 * i + 16]
        y, x = s[4] - 256 * (s[4] >= 0xF0), s[6] - 256 * (s[6] >= 0xF0)  # the top row is drawn 4 px above the screen
        if s[0] and s[2] != 0xFF and -16 < y < 144 and -16 < x < 160:
            out.append((x, y, PICTURES.get(s[0], "person"), FACING_NAMES.get(s[9], "unknown")))
    return out


@dataclass(frozen=True)
class Place:
    name: str  # as the Town Map prints it
    x: int  # Town Map grid position
    y: int


_TOWN_MAP: dict = {}
PLACE_CHARS = {0x54: "POKé", 0x4A: "PKMN"}


def town_map(rom_path) -> tuple[list[Place], list[tuple[int, Place]]]:
    """The Town Map's tables (A13): Place per outdoor map id, and (range end, Place) for indoor map ids."""
    if rom_path not in _TOWN_MAP:
        from pokemon_agent.screen import CHARMAP

        rom = Path(rom_path).read_bytes()

        def place(coords: int, ptr: int) -> Place:
            i = TOWN_MAP_BANK * 0x4000 + ptr - 0x4000
            name = "".join(PLACE_CHARS.get(b) or CHARMAP.get(b, "?") for b in rom[i:rom.index(0x50, i)])
            return Place(name, coords & 15, coords >> 4)

        e = TOWN_MAP_EXTERNAL
        outdoor = [place(rom[e + 3 * m], int.from_bytes(rom[e + 3 * m + 1:e + 3 * m + 3], "little"))
                   for m in range(TOWN_MAP_OUTDOOR)]
        indoor, i = [], TOWN_MAP_INTERNAL
        while rom[i] != 0xFF:
            indoor.append((rom[i], place(rom[i + 1], int.from_bytes(rom[i + 2:i + 4], "little"))))
            i += 4
        _TOWN_MAP[rom_path] = (outdoor, indoor)
    return _TOWN_MAP[rom_path]


def place_text(place: Place | None, map_id: int) -> str | None:
    """'PALLET TOWN (outdoors)' / '... (indoors: ...)': outdoor maps are the ones with a Town Map entry of their own."""
    if place is None:
        return None
    return f"{place.name} ({'outdoors' if map_id < TOWN_MAP_OUTDOOR else 'indoors: a building, cave or other inside area'})"


def location(rom_path, map_id: int) -> Place | None:
    """Where the Town Map says map `map_id` is (indoor maps count as their town or route)."""
    if rom_path is None or map_id is None:
        return None
    outdoor, indoor = town_map(rom_path)
    if map_id < len(outdoor):
        return outdoor[map_id]
    return next((p for end, p in indoor if map_id < end), None)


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
        status = "FAINTED" if self.hp == 0 and self.max_hp else self.status + (" (poisoned: it loses HP as you walk; the screen flashes each time)"
                                if self.status == "PSN" else "")  # RUN009 #1636-1643: walked from 10/37 to fainting
        return f"{self.name} L{self.level} HP {self.hp}/{self.max_hp} {status}; moves: {moves}"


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


_ITEM_NAMES: dict = {}


def item_name(runner: Runner, item: int) -> str:
    """The name the game prints for an item id (ROM ItemNames; HM/TM by number), cached per ROM."""
    if item >= TM_FIRST:
        return f"TM{item - TM_FIRST + 1:02d}"
    if item >= HM_FIRST:
        return f"HM{item - HM_FIRST + 1:02d}"
    if runner.rom_path not in _ITEM_NAMES:
        from pokemon_agent.screen import CHARMAP

        rom = Path(runner.rom_path).read_bytes()
        names, j = [], ITEM_NAMES_ROM
        for _ in range(ITEM_NAME_COUNT):
            k = rom.index(0x50, j)
            names.append("".join(CHARMAP.get(b, "?") for b in rom[j:k]))
            j = k + 1
        _ITEM_NAMES[runner.rom_path] = names
    names = _ITEM_NAMES[runner.rom_path]
    return names[item - 1] if 0 < item <= len(names) else f"item {item}"


_DEX: dict = {}


def pokedex_numbers(rom_path) -> dict[str, int]:
    """Species name (as the game prints it) -> Pokédex number, from the ROM's name and Pokédex-order tables."""
    if rom_path not in _DEX:
        from pokemon_agent.screen import CHARMAP

        rom = Path(rom_path).read_bytes()
        out = {}
        for i in range(MON_NAME_COUNT):
            raw = rom[MON_NAMES_ROM + i * MON_NAME_LEN:MON_NAMES_ROM + (i + 1) * MON_NAME_LEN].split(b"\x50")[0]
            if dex := rom[DEX_ORDER_ROM + i]:
                out["".join(CHARMAP.get(b, "?") for b in raw)] = dex
        _DEX[rom_path] = out
    return _DEX[rom_path]


def read_owned(runner: Runner) -> frozenset[str] | None:
    """Species marked caught in the Pokédex (A14), by name."""
    if not is_known(runner) or not runner.rom_path:
        return None
    flags = runner.read_bytes(POKEDEX_OWNED, 19)
    return frozenset(name for name, dex in pokedex_numbers(runner.rom_path).items()
                     if flags[(dex - 1) // 8] >> ((dex - 1) % 8) & 1)


def read_bag(runner: Runner) -> list[tuple[str, int]] | None:
    """Bag (A2): (item name, quantity) in bag order, what the ITEM menu lists."""
    if not is_known(runner):
        return None
    count = min(runner.read_bytes(BAG_COUNT)[0], MAX_BAG)
    raw = runner.read_bytes(BAG_ITEMS, 2 * count) if count else b""
    return [(item_name(runner, raw[i]), raw[i + 1]) for i in range(0, len(raw), 2) if raw[i] != 0xFF]


def read_money(runner: Runner) -> int | None:
    """Money (A2), as the start menu's trainer card shows it."""
    if not is_known(runner):
        return None
    raw = runner.read_bytes(MONEY, 3).hex()
    return int(raw) if raw.isdigit() else None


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
