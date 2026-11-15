"""ROM profile (A8): the one table of RAM addresses the game-facing code may read.

Only the values allowed by the observation policy (DESIGN_AMENDMENTS A2) live here.
Reads are enabled only when the ROM's SHA-1 is known; otherwise readers return
`unavailable`. Addresses are verified in docs/ROM_PROFILE.md.
"""

from __future__ import annotations

from dataclasses import dataclass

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
