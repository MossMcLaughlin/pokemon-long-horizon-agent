# Stage 03 — Environment & Perception: Decision Summary (Revision 1.2)

**Original research:** 3 November 2026; **last revision:** 4 November 2026  
**Status:** Owner-approved **navigation and restricted on-demand player-resource data policies**; technical implementation remains research-stage and unvalidated.  
**Full specification:** [STAGE_03_ENVIRONMENT_AND_PERCEPTION_SPEC.md](STAGE_03_ENVIRONMENT_AND_PERCEPTION_SPEC.md)  
**Changes:** [STAGE_03_REVISION_NOTES.md](STAGE_03_REVISION_NOTES.md)

## Main decision

Adopt a **minimal structured hybrid (`O1-NAV`) with separately approved numeric navigation and on-demand filtered player-resource reads**. The Environment may read only the **current numeric map ID** and the player's **map-local X and Y coordinates**, through a narrow read-only, ROM-validated adapter. This is a privileged navigation input and must be disclosed in evaluations; it is *not* a screenshot-only agent.

The Environment supplies measurements and uncertainty. The **Agent** owns semantic place names, identified NPCs/buildings, explored paths, map connections, goals, and route memory. It cannot look up a map ID to discover that a building is a Pokémon Center; it must establish that meaning from gameplay evidence and remember it.

## What the Environment can expose

| Data | Status | Why |
|---|---|---|
| `map_id`, `x`, `y` | **Newly owner-approved** read-only navigation values | Location continuity without building a complex vision-based localization system |
| Current rendered frame or relevant visual regions | Existing candidate, **on demand** | Understand unfamiliar visuals and preserve evidence; no requirement to save screenshots constantly |
| Actually displayed dialogue, menus, choices, naming keyboard | Existing candidate; decoder still needs testing | Handle interactions without an LLM call for every frame |
| **Party, bag/inventory and money** | **Owner-approved on-demand read-only projection (4 Nov 2026)** | No menus required; only party count, species/nickname, level, current/max HP, status, validated player-visible moves/PP, item identities/counts, and player money |
| Collision data, full map geometry, warp destinations, NPC/object lists, map-to-name lookup, hidden quest flags, RNG, unseen enemy information | **Excluded** | Preserve exploration, agent planning and bounded information access |

**Key distinction:** Map ID is an opaque numeric key. Position is local to the map. These values do **not** identify the building, NPC, exit or traversable route; the Agent must discover and store those meanings.

## On-demand resources: approved change AM03-05

The Agent can request its own **party summary**, **bag/inventory** or **money** without opening the game's menus. The Runner returns only narrowly selected read-only fields; the Environment normalizes and marks them current, partial, stale or unavailable. Hidden Pokémon attributes, enemy data, quest flags, full map data and raw wrapper access remain prohibited. This is information-policy permission, **not proof that the reader works** with the actual ROM. Missing or inconsistent reads must be reported or checked through normal menu gameplay.

## Reliability and simplicity

- Runner remains sole owner of PyBoy inputs, frames and read-only captures; Environment does not advance time.
- Do **not** create a secondary visual SLAM system for normal O1-NAV navigation. Use graphics/VLM only when semantically helpful or the location reader is unavailable.
- Read three approved fields coherently, tagged by ROM profile, run/epoch/frame; return `transitional` or `unknown` during ambiguous warps/fades and never invent a location.
- Compare before/after positions to distinguish a confirmed step, no displacement, and map transition, but do not assume stillness means a wall or coordinate arrival means a task is complete.
- Naming menus are interactive keyboards, not ordinary dialogue. NPC/building identification uses visible appearance and interaction evidence, not preloaded game labels.
- A wild battle interrupts route following; Controller returns an interruption, Agent suspends the task and resumes or replans from fresh position evidence and its learned route graph.

## Validation added

All **ENV-T01–ENV-T15** remain. **ENV-T08/T10/T11** explicitly cover resource accuracy/freshness and hidden-data leakage; **ENV-T14** and **ENV-T15** require: (1) correct map ID/X/Y across moves, room transitions, encounters and save/restore, with safe unknown values during unstable frames; and (2) learning a new Center/Mart/NPC, navigating across learned map connections, handling an encounter and resuming without preloaded routes, NPC IDs or collision data.

Public PyBoy documentation supports memory reads; the Red/Blue disassembly names `wCurMap`, `wXCoord`, and `wYCoord`. **Their validity for the exact user ROM and pinned PyBoy version has not been tested.** [PyBoy API](https://docs.pyboy.dk/api/pyboy.html) · [pokered WRAM](https://github.com/pret/pokered/blob/master/ram/wram.asm) · [pokered overworld](https://github.com/pret/pokered/blob/master/home/overworld.asm)

## Stage 04 handoff

Design bounded controller actions that use validated map/coordinate changes when available, stop for battle/dialogue/menu/transition, and return actual results rather than assumed button success. They must also terminate safely when position is unknown. Agent task suspension and long-term map memory belong to Stages 05–06.

**Decision:** Numeric navigation and narrow on-demand player-resource permissions are approved; actual readers/decoders, source reliability, comparative costs and final contracts still require Stage 07 testing and Stage 08 reconciliation. No production code was changed.
