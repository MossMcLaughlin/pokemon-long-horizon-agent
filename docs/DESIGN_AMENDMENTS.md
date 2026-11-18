# Design amendments to v1.1 (owner-approved 14 Nov 2026)

These override `SPEC_DIGEST.md` and `docs/design/` where they conflict. Baseline = design v1.1 + these amendments. Append new amendments at the bottom with a date; do not rewrite old ones.

## A1 Text and menus (C1)
Primary reader: the 20×18 on-screen tile buffer (`wTileMap`), decoded with the Gen 1 character map. It reads only what is currently displayed. Cursor ▶ and prompt ▼ come from the same buffer. A vision model is the fallback for screens the decoder can't classify. Never read unprinted text or script data.

## A2 Observation policy O1-NAV v1.3 (C2)
Allowed read-only values:
- Screen: rendered frame (on request) and the tile buffer (A1).
- Navigation: `map_id`, `x`, `y` (opaque numeric; no names).
- Mode helpers: `in_battle` (none / wild / trainer) and `player_facing` (up/down/left/right). Both mirror what a player sees.
- Resources on request (built at M07): party summary (species, nickname, level, HP/max, status, moves, PP), bag items and counts, money.

Everything else is denied: other RAM, menu index variables, event/badge flags, collision, warps, map names, NPC lists, enemy exact stats/moves/roster, RNG. A post-run verifier may read privileged state but never feeds gameplay. Widening this list requires owner approval.

## A3 Contracts, simplified (C3)
Keep: termination vs outcomes as separate fields; three separate meanings of "completed" (controller / task / milestone); unknown stays unknown; finite budgets; one writer.
`ObservationRef` = `(epoch, step)`. Epoch increments on restore or manual takeover; actions from an old epoch are rejected with no input.
`ActionResult` minimal fields: `termination, reason, outcomes, frames, inputs, before, after, text_pages, choice, issues`.
Deferred until a real bug needs them: action-id replay ledger, capture ids, menu-instance ids, per-fact provenance wrappers, SHA-256 manifests, `pending_review` state machine.

## A4 Runtime modes (C4)
Agent runs headless by default; `--watch` opens a window. Manual play is a separate command that starts from a checkpoint. No hot takeover.

## A5 Spatial memory (C5)
Per map: grid of visited cells, blocked moves stored per (cell, direction), observed warp/door links (from → to, both sides observed). BFS on the grid. Reverse of a warp or ledge is unknown until traversed. Leads (unvisited exits/branches) stored with direction and status. At decision points the planner receives the current frame plus a small ASCII map of what is known.

## A6 Milestone order (C6)
M00 bootstrap · M01 runner · M02 environment (nav, mode, facing, text/menu decoder) · M03 controller · **M04a** model adapters, agent loop, memory, counters, spend guard · **M04b** navigation skill · M05 directed smoke test · M06 broad goal + starter + milestone/checkpoint machinery · M07 battle, NPC interaction, **resource readers** · M08 capture, healing, nested interruptions · M09 Brock · M10 later game (scoped after Brock).

## A7 Process (C7)
Tasks are small (M01a, M01b…). Each session: `/task-start`, work, tests, `/task-report`, commit. Owner go/no-go at milestone boundaries only. Report ≤ 15 lines. Deviations go to `docs/DECISIONS.md`.

Regression set (each becomes a named test with a saved state fixture):
| ID | Scenario | First needed |
|---|---|---|
| R01 | Press/release each button; nothing stays held | M01 |
| R02 | Save/restore state; epoch bumps; stale action rejected | M01 |
| R03 | Step while facing another way → `turn_only` | M03 |
| R04 | Step into wall/NPC → `no_progress`, no permanent wall | M03 |
| R05 | Bedroom stairs → `scene_transition`, no crash | M03 |
| R06 | Mom dialogue: all pages captured in order, no skipped text | M03 |
| R07 | YES/NO prompt: helper stops; only explicit selection confirms | M03 |
| R08 | Naming keyboard detected as naming, not dialogue | M03 |
| R09 | Oak walk/talk cutscene completes without deadlock | M03 |
| R10 | Leave house → outdoors → different building (M05 gate) | M05 |
| R11 | Wild battle interrupts navigation; route resumes after | M07 |
| R12 | Agent/memory checkpoint restore resumes coherently | M06 |
| R13 | Catch a wild Pokémon: ITEM lists the bag, a ball is thrown by menu selection, the battle record says "caught it" (balls put in the bag by a labelled test-fixture write) | M08 |
| R14 | Heal at a Pokémon Center through the agent's own options (state from an agent run) | M08 |
| R15 | Use a Potion from the START menu (START → ITEM → POTION → USE → the Pokémon) through the agent's options | M08 |
| R16 | Exploring along a map's edge does not cross a known exit sideways into the next map (Viridian/Route 1 border) | M07 |
| R17 | On the naming keyboard, "finish naming" (START) leaves it and keeps the Pokémon's own name | M06 |

## A8 ROM access (C8)
Values are read through `rom_profile.py`: one table of addresses (see `docs/ROM_PROFILE.md`), checked against the ROM's SHA-1 at startup. No use of PyBoy's game wrapper in gameplay code (it exposes mutating methods). If the ROM hash is unknown, readers return `unavailable`.

## A9 Scope and spend (C9)
Plan for Brock. Champion is scoped after Brock.
Spend: free models only (`:free` on OpenRouter) until the owner sets a paid cap. Enforced in code: `config/models.toml` has `max_spend_usd = 0`; any non-free model call is refused while the cap is 0. Claude must ask before proposing a paid model.

## A10 New-game fixture (C10)
`setup_newgame` script (labelled INSTRUMENTED-FIXTURE) presses through title and intro using the first preset names, sets text speed to FAST and battle animations OFF in the Options menu, and saves `fixtures/states/newgame.state` at the first controllable frame. Episodes starting from it are labelled AUTONOMOUS-NEW (setup skipped). Text speed is recorded in every run manifest.

## A11 Models: modular by design
- Roles: `plan` (strategic), `choose` (pick from given options), `interpret` (text/image → facts). Code asks for a role, never a model.
- `config/models.toml` maps each role to a provider + model id + options. Swapping a model = editing one line.
- One adapter per API style. First: OpenAI-compatible chat (covers OpenRouter, and local servers such as Ollama/LM Studio by changing `base_url`). Later, if wanted: a typed-decision adapter (Jev).
- Every call returns `(result, usage)` and is logged with model id, latency, tokens and cost (reported/estimated/unknown).
- Free-tier realities: OpenRouter `:free` models are rate-limited per account (about 20/min; 50/day under $10 lifetime purchases, 1,000/day after). The agent must back off on HTTP 429 and must not retry a game action because of a network retry.
- Secret: `OPENROUTER_API_KEY` in `.env` (git-ignored, never read by Claude Code).

## A12 Smaller notes
- Design v1.1 + these amendments is the approved baseline (stage docs saying "proposed" are superseded).
- Project instruction file is `CLAUDE.md` (the design's `AGENTS.md` references map to it).
- K1 "general knowledge only" cannot be enforced on pretrained models; run manifests state this honestly.

## A11 On-screen walkability, exits and people (owner-approved 14 Nov 2026)
Added to the A2 allowed list, **for cells currently visible on screen only**:
- Walkable / blocked per visible map cell, from the current tileset's walkable-tile list (`wTilesetCollisionPtr`) applied to the tile buffer — the same rule the game uses.
- Door/exit **positions** from the current map's warp table (`wNumberOfWarps`, `wWarpEntries`); destinations are never read (the agent learns them by using the exit).
- People on screen: positions from the sprite table (OAM `0xFE00`), i.e. what is drawn.
Still denied: warp destinations, map names, NPC lists or anything off screen, event flags, enemy hidden data, RNG. Read through `rom_profile.py` only (A8; no game wrapper in gameplay code — tests may use it to cross-check).

## A13 Location names, Town Map layout, people's appearance (owner-approved 15 Nov 2026)
What a human player has, added to the allowed list:
- **Location name** of the current map, always: the name the Town Map gives it, from the ROM's Town Map tables (`ExternalMapEntries` 0x71313 per outdoor map, `InternalMapEntries` 0x71382 for indoor ranges; names in bank 0x1C). Indoor maps get their town's name, marked "indoors". Maps already walked are listed by name.
- **Town Map layout for the planner only**: outdoor places within 4 Town Map squares of the current one, with direction and distance ("ROUTE 1 (1 north)"). Positions only: nothing about connections, what is open, or story order.
- **People's appearance**: the picture id of each sprite the game is drawing (`wSpriteStateData1` 0xC100: picture id, image index 0xFF = not drawn, screen y/x, facing), shown as appearance words; characters a player recognises on sight get their name (PROF.OAK, MOM, rival, nurse). Visible sprites only; hidden ones (image 0xFF) stay hidden. Person positions now come from this table (screen pixels, same geometry as A11) instead of OAM.
- **Sign positions** (added 15 Nov 2026, owner-approved): cells of signs and readable objects on the current map (`wNumSigns` 0xD4B0, `wSignCoords` 0xD4B1, (y, x) pairs), marked `S` only when on screen. Which text a sign shows (`wSignTextIDs`) is never read.
Still denied: warp destinations, off-screen collision/NPCs, event flags, enemy hidden data, RNG, item/bag contents beyond what the menus show.

## A14 Pokédex caught marks (owner-requested 18 Nov 2026)
What a player sees in the Pokédex (a ball beside each species caught), added to the allowed list:
- **Caught marks**: `wPokedexOwned` (0xD2F7, 19 bytes, one bit per Pokédex number), mapped to species names with the ROM's `MonsterNames` (0x1C21E, 10 bytes each by internal id) and `PokedexOrder` (0x41024) tables. Used to tell, in a wild battle, whether the Pokémon on screen (by the name the battle screen prints) was caught before. The enemy's species is never read from RAM; seen marks (`wPokedexSeen`) are not used.

