# ROM profile — Pokémon Blue (USA/Europe)

Addresses are pret/pokered symbol names. Code table: `src/pokemon_agent/rom_profile.py` (enabled only for the SHA-1 below). Verified in M02a (2026-11-14) by inputs from `newgame.state`; evidence in `tests/test_rom_profile_rom.py`. "partial" = only a resting value seen; full check scheduled.

## Identity
| Item | Expected | Verified |
|---|---|---|
| Header title (0x134–0x143) | `POKEMON BLUE` | yes (M00a) |
| SHA-1 | `d7037c83e1ae5b39bde3c30787637ba1d4c48ce2` | yes (M00a) |

## Allowed reads (O1-NAV v1.3)
| Name | Symbol | Address | Type | Verified |
|---|---|---|---|---|
| Screen tile buffer 20×18 | wTileMap | 0xC3A0 | 360 bytes | yes: menus, Oak text, ▼ 0xEE, ▶ 0xED, border 0x79 |
| Current map id | wCurMap | 0xD35E | u8 | yes: 0x26 bedroom → 0x25 via stairs. Note: already 0x26 at the title menu |
| Player Y | wYCoord | 0xD361 | u8 | yes: walk up 6→1 |
| Player X | wXCoord | 0xD362 | u8 | yes: walk right 3→5, left 3→2 |
| In battle | wIsInBattle | 0xD057 | 0 none, 1 wild, 2 trainer, 0xFF lost | partial: 0 in overworld; battle values in M07 |
| Player facing | wSpritePlayerStateData1FacingDirection | 0xC109 | 0 down, 4 up, 8 left, 0xC right | yes: all four by 2-frame taps |
| Party count | wPartyCount | 0xD163 | u8 (M06b: milestone verification) | yes: 0 at new game and after declining; 1 right after taking the starter (R07) |
| Walkable tiles (A11) | wTilesetCollisionPtr | 0xD530 (ptr, list in ROM bank 0, 0xFF-terminated) | screen-cell walkability = bottom-left tile in list | yes: equals PyBoy `game_area_collision` in bedroom, downstairs, outside (`test_screen_map_rom.py`) |
| Exit positions (A11) | wNumberOfWarps / wWarpEntries | 0xD3AE / 0xD3AF (4 B: y, x, dest warp, dest map) | positions only; destinations never read | yes: bedroom stairs (7,1); downstairs (2,7), (3,7), (7,1); outside door (5,5) |
| Sprites (A11) | OAM | 0xFE00 (40 × y+16, x+8, tile, flags) | person cell = sprite pixel → (x−64)//16, (y+4−64)//16 | yes: Mom at (5,4) downstairs |
| Party mons | wPartyMons | 0xD16B | 6 × 44 bytes; read: HP 1-2, status 4, moves 8-11, PP 29-32 (low 6 bits), level 33, max HP 34-35 | yes: CHARMANDER L5 HP=max, SCRATCH/GROWL with PP after the starter (`test_party_reader_after_taking_the_starter`) |
| Party nicknames | wPartyMonNicks | 0xD2B5 | 6 × 11, 0x50-terminated | yes: CHARMANDER (filled only after the nickname prompt is answered) |
| Move names (ROM text) | MoveNames | ROM 0xB0000 (bank 0x2C) | 165 names, 0x50-terminated; what the game prints | yes: POUND first, TACKLE id 33, STRUGGLE last |
| Bag count / items | wNumBagItems / wBagItems | 0xD31D / 0xD31E | (id, qty) pairs (M07) | partial: count 0 at new game |
| Money | wPlayerMoney | 0xD347 | 3 bytes BCD (M07) | partial: `00 30 00` = 3000 at new game |

Party record (44 bytes): use only species, current HP, status, moves, PP (low 6 bits), level, max HP. Never expose DVs or stat experience.

## Character map (tile id → char), Gen 1 English
| Range / id | Meaning |
|---|---|
| 0x80–0x99 | A–Z |
| 0xA0–0xB9 | a–z |
| 0xF6–0xFF | 0–9 |
| 0x7F | space |
| 0xE8 | `.` |
| 0xF4 | `,` |
| 0xE6 / 0xE7 | `?` / `!` |
| 0xE3 | `-` |
| 0xE0 | `'` |
| 0xED | ▶ (menu cursor) |
| 0xEC | ▷ (inactive cursor) |
| 0xEE | ▼ (text prompt) |
| 0x79–0x7E | text box border pieces |
| 0x50 | string terminator (not seen on screen) |

| 0xBA | é (seen: POKéMON in start menu) |
| 0xEC / 0xED / 0xEE | ▷ inactive cursor (options screen) / ▶ cursor / ▼ prompt — all seen |
| 0x79 0x7A 0x7B / 0x7C / 0x7D 0x7E | box ┌ ─ ┐ / │ / └ ┘ — seen; titles can sit in the top border (`NAME`) |
| 0x9A–0x9F, 0xE1–0xE3, 0xEF–0xF5 | ( ) : ; [ ] PK MN - ♂ ¥ × . / , ♀ — seen on the naming keyboard |
| 0xBB–0xBF, 0xE4, 0xE5 | 'd 'l 's 't 'v 'r 'm — from pret charmap, not yet seen |

Code: `src/pokemon_agent/screen.py` (`CHARMAP`). Anything not in the map decodes to `?` and marks the line `partial`. Known limits: title screen logo tiles decode as letters (mode stays `unknown`); options screen has inline cursors (`inline_cursor` issue, option split unknown).

## Fixture-only reads (INSTRUMENTED-FIXTURE, never agent-visible)
| Name | Symbol | Address | Verified |
|---|---|---|---|
| Options | wOptions | 0xD355 | yes: 0x03 default (MEDIUM, anim ON) → 0x81 (FAST, anim OFF) |
| Player name | wPlayerName | 0xD158 | yes: BLUE |
| Rival name | wRivalName | 0xD34A | yes: RED |
| Joypad latch | hJoyInput | 0xFFF8 | yes: button bits (M01a) |
| Sprite state (A13) | wSpriteStateData1 | 0xC100 (16 × 16 B) | yes: Oak 0x03, rival 0x02, starter balls 0x3D, Pokédex 0x41, Mom 0x33, girl 0x0D, fisher 0x2F, scientist 0x20; image 0xFF when hidden |
| Town Map outdoor (A13) | ExternalMapEntries (ROM) | 0x71313 (37 × 3 B) | yes: map 0 PALLET TOWN (2,11), 12 ROUTE 1 (2,10) |
| Town Map indoor (A13) | InternalMapEntries (ROM) | 0x71382 (4 B, 0xFF ends) | yes: maps 37, 40 → PALLET TOWN; 0x29 → VIRIDIAN CITY |
| Signs (A13) | wNumSigns, wSignCoords | 0xD4B0, 0xD4B1 ((y, x) × n) | yes: Pallet Town 4 signs (13,13), (7,9), (3,5), (11,5); house 1F TV (3,1); Oak's lab 0 |
| Bag | wNumBagItems / wBagItems | 0xD31D / 0xD31E | count, then (item id, quantity) pairs, 0xFF ends, max 20 (A2 bag) | yes: empty after the starter (`test_party_reader_after_taking_the_starter`) |
| Money | wPlayerMoney | 0xD347 | 3 bytes BCD (A2 money) | yes: ¥3000 at the start of a new game |
| Item names | ROM ItemNames | 0x472B (bank 1) | 0x53 names, 0x50-terminated, id 1 = MASTER BALL; HM01.. from 0xC4, TM01.. from 0xC9 (named by number, as the game does) | yes: POKé BALL = 4, OAK's PARCEL = 0x46 |
| Tileset headers (D-087) | ROM Tilesets | 0xC7BE (24 × 12 B) | bytes 5-6 collision pointer (matched against wTilesetCollisionPtr), byte 10 grass tile | yes: overworld grass 0x52, forest 0x20, plateau 0x45 |
| Water tilesets (D-103) | ROM WaterTilesets | 0xE8E0 (0xFF ends) | tileset ids where SURF works; water 0x14, shore 0x32/0x48 (not 0x32 in SHIP_PORT) | yes: Pallet Town south shore (4-7, 14-17), SURF and back onto land |
| Cut trees (D-103) | UsedCut compares | 0xEF65 | 0x3D overworld, 0x50 gym (DOJO shares the gym's header) | yes: Route 2 (5,10) cut with the agent's options |
| Ledges (D-103) | ROM LedgeTiles | 0x1A6CF (4 B, 0xFF ends) | (facing, tile stood on, ledge tile, button); overworld tileset only | yes: Viridian row 27 under the Center jumped; Route 2 gate-house wall tiles are not ledges |
| Tile-pair walls (D-103) | ROM TilePairCollisionsLand / Water | 0x0C7E (3 B, 0xFF ends, water table next) | (tileset, tile, tile): no step between the two, either way | yes: Mt. Moon 1F (9,22)-(10,22) |
