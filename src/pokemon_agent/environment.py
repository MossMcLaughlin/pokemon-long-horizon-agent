"""Environment: one frozen observation built from the allowed reads (A1, A2).

Never presses buttons or advances time.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from pokemon_agent import rom_profile, screen_map
from pokemon_agent.runner import Runner
from pokemon_agent.screen import ScreenRead, classify_mode, decode


@dataclass(frozen=True)
class Observation:
    ref: tuple[int, int]  # (epoch, step)
    frame_count: int
    mode: str
    nav: rom_profile.Nav
    screen: ScreenRead | None  # None on an unknown ROM
    screen_map: screen_map.ScreenMap | None = None  # overworld only (A11)
    party: tuple = ()  # own party (A2): rom_profile.PartyMon
    place: rom_profile.Place | None = None  # where the Town Map puts the current map (A13)
    bag: tuple = ()  # (item name, quantity) (A2)
    money: int | None = None  # (A2)
    owned: frozenset = frozenset()  # species caught, as the Pokédex marks them (A14)

    @property
    def place_text(self) -> str | None:
        return rom_profile.place_text(self.place, self.nav.map_id)


def observe(runner: Runner) -> Observation:
    cap = runner.capture()
    nav = rom_profile.read_nav(runner)
    tiles = rom_profile.read_tile_map(runner)
    if tiles is None:
        return Observation(cap.ref, cap.frame_count, "unknown", nav, None)
    screen = decode(tiles)
    mode = classify_mode(screen, cap.frame, nav.in_battle)
    if mode == "transition" and nav.status == "current":
        nav = replace(nav, status="transitional")
    smap = None
    if mode == "overworld" and nav.status == "current":
        smap = screen_map.build(tiles, rom_profile.read_walkable_tiles(runner), rom_profile.read_exit_cells(runner),
                                rom_profile.read_people(runner) or [], nav.x, nav.y,
                                rom_profile.read_sign_cells(runner) or [], rom_profile.read_grass_tile(runner))
    place = rom_profile.location(runner.rom_path, nav.map_id) if nav.status != "unavailable" else None
    return Observation(cap.ref, cap.frame_count, mode, nav, screen, smap, tuple(rom_profile.read_party(runner) or ()),
                       place, tuple(rom_profile.read_bag(runner) or ()), rom_profile.read_money(runner),
                       rom_profile.read_owned(runner) or frozenset())
