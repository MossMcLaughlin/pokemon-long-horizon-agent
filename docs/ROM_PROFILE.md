# ROM profile — Pokémon Blue (USA/Europe) — DRAFT, unverified

Addresses are from the pret/pokered symbol names, written from memory. Every row must be verified on the actual ROM in M02a (move the player / open a battle and watch the value change) before any gameplay code relies on it. Mark each row verified/wrong in the last column.

## Identity
| Item | Expected | Verified |
|---|---|---|
| Header title (0x134–0x143) | `POKEMON BLUE` | |
| SHA-1 | `d7037c83e1ae5b39bde3c30787637ba1d4c48ce2` | |

## Allowed reads (O1-NAV v1.3)
| Name | Symbol | Address | Type | Verified |
|---|---|---|---|---|
| Screen tile buffer 20×18 | wTileMap | 0xC3A0 | 360 bytes | |
| Current map id | wCurMap | 0xD35E | u8 | |
| Player Y | wYCoord | 0xD361 | u8 | |
| Player X | wXCoord | 0xD362 | u8 | |
| In battle | wIsInBattle | 0xD057 | 0 none, 1 wild, 2 trainer, 0xFF lost | |
| Player facing | wSpritePlayerStateData1FacingDirection | 0xC109 | 0 down, 4 up, 8 left, 0xC right | |
| Party count | wPartyCount | 0xD163 | u8 (M07) | |
| Party mons | wPartyMons | 0xD16B | 6 × 44 bytes (M07, filtered) | |
| Party nicknames | wPartyMonNicks | 0xD2B5 | 6 × 11 (M07) | |
| Bag count / items | wNumBagItems / wBagItems | 0xD31D / 0xD31E | (id, qty) pairs (M07) | |
| Money | wPlayerMoney | 0xD347 | 3 bytes BCD (M07) | |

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

Anything not in the map decodes to `?` and marks the page `partial`.
