# Pokemon Blue Agent Stage 03 Environment and Perception

**Version:** 1.2 — integrated owner-approved navigation and player-resource observation policy  
**Original research date:** 3 November 2026  
**Last policy revision:** 4 November 2026  
**Review status:** Owner approved restricted read-only current map ID and player X/Y coordinates on 3 November 2026, and on-demand read-only player party/bag/money projections on 4 November 2026. Both permissions are subject to the explicit field allowlist; implementation details and reliability remain unverified.  
**Upstream:** Approved Stage 00 charter; Stage 01 accepted provisionally with K1 general Pokemon knowledge; accepted Stage 02 runtime direction.  
**Downstream:** Stage 04 controller; Stage 05 agent and memory; Stage 06 gameplay skills; Stage 07 evaluation; Stage 08 integration.  
**Assignment:** Assignment 03 in `pokemon_agent_design_research_spec_v2.md`.

## 1 Purpose and recommendation

Find the smallest observation system that supports reliable decisions in Pokemon Blue without turning perception into a second research project. An observation should tell the agent what is known now, which source supplied it, what remains uncertain, and which earlier facts may be stale. It must not choose goals or press buttons.

**Approved policy direction:** Use a **minimal structured hybrid with a navigation-only extension (`O1-NAV`)**: available rendered frame data, validated currently displayed text/menu facts, explicitly requested allowlisted player resources, and a read-only `(map_id, x, y)` player position tuple. Frames are an on-demand in-memory evidence source, not an obligation to write screenshots or call a VLM for every action. Use a VLM only for novel or ambiguous visual interpretation. Exclude collision maps, map geometry, warp destinations, pre-labeled building/NPC identities, hidden quest flags, RNG and unrevealed opponent information. Measure the implementation cost of this baseline; do not assert a verified cost advantage.

**The owner has now approved both portions of the restricted O1-NAV policy:** (1) numeric current map ID and map-local player X/Y for navigation, and (2) explicitly requested, filtered player-owned party, bag/inventory and money data without opening the in-game menus. These are advantages over screen-only play and must be declared in evaluations. The approved resource access does **not** include arbitrary wrapper fields, hidden individual values or unrestricted RAM reads. The Agent must still discover and maintain semantic place meanings, known paths, encounters and routes. Section 4 specifies the boundaries.

This changes neither the selected emulator nor the single-owner runtime. **The owner has approved the O1-NAV navigation and resource-access policy**, but neither emulator/ROM reader has been validated and no production implementation is authorized by this research document. Separate O0 evaluation runs must remain strictly screen-only; a stalled O0 controller cannot secretly read O1-NAV fields. If the approved coordinate reader proves unreliable, return `unknown` and use bounded recovery; any wider data access needs separate approval.

### Evidence and limits

- **DOC-VERIFIED:** Public PyBoy APIs expose screen, tile and sprite views and Gen I resource readers. The inspected documentation identifies itself as v2.9.0; PyPI lists that release. This is not verification of the installed wheel. [S1-S6]
- **DOC-VERIFIED:** Original-game disassembly describes character encoding, screen text buffering, text waits with and without arrows, scripted movement, and the `wCurMap`, `wXCoord`, `wYCoord` fields. PyBoy provides memory reads. These establish a specific candidate read adapter, not a tested ROM profile. [S7-S11, S15-S17]
- **HISTORICAL:** Facing-only movement, stairs, Mom dialogue and Oak timing failures are reported project scenarios.
- **OWNER-APPROVED POLICY CHANGES:** Current numeric map ID and map-local X/Y (3 November 2026), and on-demand party/bag/money access through the narrow UI-equivalent projection (4 November 2026). **PROPOSED / UNVERIFIED:** ROM reader fidelity, decoder implementation, final observation contract, measured cost/reliability and failure thresholds. These approvals do not permit hidden fields or game-state mutation.
- **UNKNOWN / TEST REQUIRED:** Text decoding fidelity, mode/readiness recognition, viewport reconstruction, resource normalization, actual ROM map/coordinate profile, transition-time coherence, cost and latency on the actual Mac.

No emulator, ROM, saved state, model inference or game-perception benchmark was executed for this stage. No repository checkout or hardware report was supplied. Public documentation and source were inspected; no release-tag/source equivalence or ROM-specific address profile was established.

### Requirement traceability

| Requirement | Environment responsibility | Main validation |
|---|---|---|
| REQ-F03, REQ-N03/N04 | Evidence, source, freshness, unknowns | ENV-T01/T02/T10/T11 |
| REQ-F04/F07 | Mode, dialogue, choices and cursor cues | ENV-T03/T04/T05 |
| REQ-F08/F12 | Position tuple, observed motion, scenes and landmarks; Agent retains semantic map | ENV-T06/T07/T14/T15 |
| REQ-F14/F15/F17 | Visible battle information, player resources, milestone evidence | ENV-T08/T09 |
| REQ-F09/F18 | Immutable snapshots, epoch and cache coherence | ENV-T01/T10 |
| REQ-N01/N08/N09/N10 | Small extraction path, selective refresh, measurable total cost | ENV-T12/T13 |

## 2 Ownership and boundaries

Inherit Stage 02's Runner as the only owner of the raw PyBoy object and the only frame clock. Environment specifies which approved values it needs; Runner captures copies at a controlled observation boundary. Environment interprets those copies. Do not hand raw emulator, wrapper, memory-view or callback access to the Agent or Controller.

| Component | Owns | Does not own |
|---|---|---|
| Runner | Frozen capture, render/frame identity, allowlisted read-only position and requested player-resource capture, epoch changes | Independent semantic planning |
| Environment | Evidence projection, current-screen parsing, typed `map_id/x/y` observation, local change cues, unknowns | Button decisions, gameplay waiting, semantic place naming, long-term world map |
| Controller | Bounded actions, inspection cadence, interruption and result semantics | Rewriting uncertain observations into known success |
| Agent | Goals, semantic NPC/building identification, learned route/place graph, inspection decisions and recovery | Bypassing the observation policy |
| Evaluator | Independent labels and privileged post-run verification | Feeding hidden success or location facts into gameplay |

Capturing another view of the same frozen frame does not advance the game. A text page cannot finish printing because Environment was called repeatedly. When later evidence requires elapsed frames or opening a menu, the Agent/Controller requests a bounded action through Runner. Environment can report `needs_later_frame` or `needs_menu_inspection`; those are observation limitations, not tool calls that move the game.

Keep derived short-term history only where it supports comparison: previous relevant frame, current text session and recent mode evidence. The explored map, semantic place names, map-ID-to-learned-name association, quest facts and remembered inventory belong to Agent memory. Environment returns a current patch or event; it does not silently rewrite a global world model.

## 3 Source capability and provenance matrix

The columns below describe possible evidence, not promises of reliable extraction. Unknowns must survive into the observation.

| Fact | Screenshot evidence under O0 | Graphics-assisted evidence under O1 | Read-only game-state evidence | Main limitation |
|---|---|---|---|---|
| Displayed text | VLM or glyph matching of visible pixels | Visible, validated tile/glyph decoding | `wTileMap` candidate if separately allowed | Font context, partially printed text, display lag; unseen script text is forbidden |
| Choice labels and cursor | Visible choice region and pointer | Displayed glyphs/pointer with screen layout | Menu variables could assist but are outside the proposed initial allowlist | A cursor index alone does not establish an active menu or its labels |
| Overworld or battle appearance | Visual scene/UI interpretation | Recognized graphics layouts plus visual evidence | A battle flag is technically possible with a ROM profile | No single built-in wrapper method was verified to provide complete modes/readiness |
| Player position on screen | Sprite/landmark inference | Visible OAM clusters and viewport evidence | Approved O1-NAV `map_id/x/y` is map-local, not screen pixel position | Screen anchor and map position remain distinct; sprite identities are not labels |
| Turning versus displacement | Before/after frames | Sprite pose and scene-alignment deltas | Approved O1-NAV X/Y deltas may confirm map-local displacement, not facing | During scripted motion/warps, readings can be transient; facing RAM is not approved |
| Door, Center, Mart or NPC meaning | Appearance, signs and interactions | Repeating visible patterns support detection | Map/object metadata can reveal identity or destination | A graphics ID does not mean “Oak”; destination metadata is not visually discovered |
| Walkability | Appearance plus actual attempted movement | Visible surface candidate classes | Wrapper collision helper consults game data | Classifying terrain does not cover all directional or dynamic constraints |
| Player party | Whatever the current UI shows; older inspection remembered | UI parsing | Owner-approved filtered, on-demand O1-NAV party fields | Whole raw record includes hidden or irrelevant values and setters |
| Player bag and money | Current screen, partial list or remembered values | UI parsing | Owner-approved on-demand O1-NAV bag and money projection | Broader-than-visible reads must be declared; field decoding still needs validation |
| Opponent health and moves | Displayed bar/name/level and moves actually revealed | UI parsing | Exact opposing stats/moves may exist in RAM | Exclude hidden opponent data; an HP bar is not an exact HP number |
| Story and victory progress | Actual dialogue, party, badge screen or victory scene | Same visible evidence | Event/badge flags available to independent verifier | Verifier state must not become planner input |
| Scene/map identity | Inferred scene change and learned place recognition | Visible background changes, learned fingerprints | O1-NAV returns numeric current map ID and coordinates | Map ID is not a semantic place name; read transition-time values cautiously |

### Findings that change implementation assumptions

**Screens are borrowed buffers.** PyBoy documents a 160 by 144 image and a `(144, 160, 4)` array whose backing data updates. Copy retained frames before further ticking. A reference to an old buffer is not a valid before-image. [S2]

**Hardware graphics are not semantic labels.** Tile identifiers index graphics storage, while sprites are OAM entries with coordinates and attributes. Patterns can change after ticks. A scene character may comprise multiple hardware sprites; `on_screen` is a bounding-box test, not proof of visible unoccluded pixels. These APIs reduce some detection work but do not identify people or places for us. [S3-S5]

**A provided collision helper is already instrumented.** The inspected Gen I helper combines the background with a RAM collision pointer/table and samples terrain. It remains **unapproved broader navigation instrumentation**, not “just image processing.” Its output also needs tests for NPCs, ledges, doors and other directional constraints. [S6]

**Resource readers require projection.** The inspected party record includes DVs and stat-experience values as well as ordinary player statistics. Expose only an explicit player-facing field projection. Never return `dict(wrapper.party[i])` as the observation schema. Resource APIs also include setters; the wrapper object itself is not a read-only capability. [S6, S12]

## 4 Observation policy and the owner-approved navigation and player-resource allowlist

Information tiers are inherited from Stage 01. An algorithm and an information tier are different: local glyph matching can be O0, while reading tile identifiers is O1 even if it yields the same word.

| Tier | Approved content if owner selects it | Exclusions relevant here |
|---|---|---|
| O0 | Rendered pixels, own actions and derived/remembered facts | Tile maps, OAM, scroll registers, RAM, decoded ROM scripts |
| O1 (comparison treatment) | O0 plus validated graphics-derived displayed facts and approved on-demand UI-equivalent player resources | Coordinates/map IDs absent unless declared O1-NAV; collision, hidden flags, unseen scripts/opponents excluded |
| **O1-NAV — approved project baseline** | Validated visible display facts, **on-demand filtered party/bag/money**, plus **numeric current `map_id` and map-local `x`, `y`** | **No** collision, full map layout, warp targets, map-name table, NPC/object roster, map boundaries, facing RAM, story flags, RNG, hidden Pokémon attributes or unseen enemy data |
| O2 extended instrumentation — not approved | Would require a separately justified and owner-approved allowlist amendment, e.g. collision | No silent expansion from O1-NAV |
| O3 diagnostic | Privileged verification and test diagnostics | Never silently supplied to the production agent |

### O1 content equivalence versus current visibility

Two interpretations are plausible and must not be conflated:

1. **Owner-approved O1-NAV resource baseline (4 November 2026):** On explicit request, supply only projected current player-owned party/bag/money fields normally inspectable through ordinary menus, **without opening those menus**. Label them `ram_ui_equivalent` with capture frame, source, field allowlist and freshness. This avoids menu navigation but changes the information-access conditions of the benchmark.
2. **Narrower O1 alternative:** Permit graphics-assisted decoding only of what is displayed now; resource values require opening the corresponding UI and remain limited to its visible subset. This better matches a player's information path but needs visibility gating, scrolling and more interactions.

The owner has explicitly approved **both** O1-NAV map-local positioning and the **narrow on-demand player-resource projection**. The current-screen-only O1 alternative and O0 remain separately labeled evaluation treatments. These permissions do not grant access to extra RAM fields, state mutation, an external route guide or hidden world information. The source boundaries are approved; the reader implementations, field normalization and cost/reliability benefits remain **unverified**.

### Approved field-access boundaries and candidate extraction mechanisms

| Group | O1-NAV permitted content (extractor still unverified) | Request and freshness | Explicitly withheld |
|---|---|---|---|
| Frame evidence | In-memory current rendered frame when relevant; selectively copy/retain event or failure evidence | Capture at authorized action boundaries as needed; model input only on demand | Blind saving of every frame or old buffers relabeled current |
| Display facts | Visible text, prompt/cursor shapes, visible choices and local screen positions | Current frame or a qualified observed interval | Offscreen tiles, queued text, future pages, whole ROM dialogue |
| **Player party — owner approved** | Party count; species/nickname, level, current/max HP, status; player-visible move identities and PP **when validated** | Explicit request; capture the current frame/epoch and source; unknown/partial during inconsistent contexts | DVs, stat experience, catch-rate internals, raw records, other hidden or unverified fields |
| **Bag and money — owner approved** | Player-owned item identities/counts (normalized from validated IDs), and current player money | Explicit request; capture frame/epoch and source; never every frame by default | Shop hidden stock/prices, other players’ data or unrelated RAM |
| Battle display | Opponent displayed identity/level, displayed health fraction, player/menu information | Capture relevant UI; unknown if not legible | Exact opposing HP, unrevealed moves/stats/AI selection/RNG |
| Local scene cues | Candidate entrances, signs, visible character clusters, displayed landmarks | Current visible region; semantic meaning remains derived and learned | Static map names, warp destinations and unseen NPC/object lists from ROM |
| Menu mechanics | Visible labels, visible cursor, scroll evidence and naming keyboard layout when rendered | Current menu instance; selection is not known unless visible/validated | Generic `wCurrentMenuItem` read without active-context proof |
| Readiness | Evidence-based hypotheses with a reason and temporal support | Unknown when cues conflict | A purported universal `input_allowed` flag inferred from one RAM bit |
| **Navigation position** | **Numeric `(map_id, x, y)` from only three approved game-state fields** | On requested observation/short navigation boundary; annotate same capture frame, profile, validity and transition uncertainty | Raw memory access, any map name, geometry, collision, warp/door destinations, NPC identifiers or quest flags |

`ram_ui_equivalent` describes this project's **owner-approved information-policy projection**, not a PyBoy API name or proof of reader accuracy. Do not implement unused resource groups simply because they are allowed: the starter milestone can defer most fields, while Brock adds only those needed. Missing groups return `not_requested`, `unavailable`, `unsupported` or `unknown` as appropriate—not fabricated empty lists. A failed requested read may fall back to normal menu inspection without expanding the allowlist.

### Enforcement

Run configuration records `O1-NAV` policy ID, navigation and resource allowlist revision, ROM identity and decoder/reader profiles. Runner captures only allowlisted values into the gameplay path; Environment returns only allowed typed fields (never raw RAM/wrapper objects). Controller's internal monitoring uses the same or a narrower observation policy. An O0 planner with RAM-based controller localization is still an instrumented system.

### Approved navigation-only read profile (`O1-NAV`)

**Scope and provenance:** The owner explicitly approved read-only access to the current map identifier and player coordinates for navigation. In the original English Red/Blue disassembly these are `wCurMap`, `wXCoord`, and `wYCoord` [S16-S17]; PyBoy exposes memory reads [S15]. This is a **ROM-dependent candidate** and must be calibrated against the actual Pokémon Blue file and selected PyBoy wheel. The agent receives the typed values only; it never receives memory addresses, a wrapper or an arbitrary reader.

**Meaning:** `map_id` is an opaque *numeric key for a current game map*, **not** an automatic label such as `POKEMON_CENTER`. `x` and `y` are coordinates **local to that map**, not global-world or screenshot pixels. Store together as one tuple because `(x, y)` alone may refer to many different maps. Do not treat an ID change as proof of a particular doorway destination without observing the transition. No map-to-name constants may be loaded into the gameplay adapter.

**Sampling:** Read the three fields as one coherent snapshot at a Runner-owned observation boundary. When the game is in a fade, warp, scripted transition, or context where position cannot be validated, return `unknown`/`transitional` and preserve the last confirmed position only as Agent memory, not as a newly measured current location. Compare consecutive confirmed tuples for movement and map changes. Turning without movement and blockage may legitimately leave the tuple unchanged; no change alone does not prove collision. Arrival at a coordinate never proves interaction success, healing or a quest milestone.

**Allowed interface (candidate, not final code schema):**

```json
{
  "navigation": {
    "map_id": 3,
    "x": 12,
    "y": 8,
    "status": "current",
    "source": "approved_position_reader",
    "profile": "validated-rom-profile-id",
    "evidence_frame": 1200
  }
}
```

The numbers above are illustrative. Valid statuses include `current`, `transitional`, `unknown`, `unavailable`, `stale`; only `current` may guide a precise next-step decision. For an invalid or unsupported ROM/profile, fail closed (`unavailable`) rather than guessing offsets. Never expose collision, warp destinations, complete maps, object lists, event flags, RNG or any other address in this profile. Adding navigation fields outside `(map_id, x, y)` requires a separate reviewed policy amendment; the independently approved player-resource fields are defined below and do not broaden navigation.

**Memory boundary:** Agent memory maintains `{map_id → learned place meaning}`, per-map observed paths, landmarks, NPC descriptions, building types inferred from interaction, door connections, and suspended objectives. A numeric map ID can re-localize the agent to a *previously learned* place; it cannot by itself say which unidentified building is a Mart, who an NPC is, or which way is walkable. A short deterministic route-following skill may consume an approved location tuple, but cannot access a map service or a collision oracle.

### Approved on-demand player-resource read profile (`AM03-05`, 4 November 2026)

**Permission and purpose:** The Agent may explicitly request its own `party_summary`, `bag`, or `money` without opening their in-game menus. This is a *source-access policy approval*, not a promise that the PyBoy wrapper returns coherent values for this ROM in every game mode. Resource readings are separate from navigation readings and from displayed text/menu extraction. Requests must name a permitted group; never auto-inject the full party and inventory into each observation or every model prompt.

**Narrow allowlist:** `party_summary` may contain party size and each member's species/nickname, level, current/max HP, status, and (after encoding validation) player-visible move names and remaining PP. `bag` may contain player-owned item identities/counts normalized from verified game IDs. `money` may contain the player's current monetary total. Any unvalidated subfield is omitted or marked unknown; fields outside this list require a separate approval. In particular, exclude hidden DVs, stat experience, catch-rate internals, opponent moves/stats/rosters, event flags, scripts, RNG and unrelated records.

**Read boundary and failure mode:** Runner performs only approved reads and captures a coherent immutable, filtered snapshot with run ID, epoch, frame, ROM/reader profile, projection version, source and quality/freshness. Environment validates/normalizes it and returns `current`, `partial`, `unknown`, `stale` or `unavailable` as justified. No Agent, Controller, skill or model receives raw PyBoy, arbitrary memory addresses, a writable wrapper or arbitrary field selection. Revalidate or refresh affected resources after encounters, healing, catches, purchases and item use. If a reader is absent, inconsistent or unsupported, use legitimate menu inspection or return uncertainty; never silently broaden memory access.

**Calibration and acceptance:** Verify fields and game-context synchronization on the pinned ROM and PyBoy build against observed UI or independent fixture ground truth (ENV-T08). Include raw-value normalization checks (e.g. species/item IDs and packed move PP), stale-resource scenarios, and negative hidden-value canaries (ENV-T10/T11). Approving access does not constitute passing these experiments. Stage 08 should carry a concise versioned combined `O1-NAV` allowlist without expanding it.

Do not expose hidden state through derived booleans such as `quest_complete`, destination names in artifact filenames, diagnostic prose, or a verifier callback. A privileged verifier may operate after the episode or in a separate channel, but its current-state verdict cannot be read by the planner or controller. If a policy change is approved, start a newly declared episode or clearly separated treatment; do not continue counting the old one unchanged.

## 5 Alternatives and smallest credible design

| Approach | Information treatment | What it saves | What we still build | Main tradeoff |
|---|---|---|---|---|
| A Direct screenshot to VLM | O0 | Least bespoke initial perception | Frozen capture, small decision context, controller monitors and uncertainty handling | Recurring vision calls; exact position/text errors can compound |
| B Screenshot with local glyph/template checks | O0 | Repeated text/cursor/change checks can avoid VLM calls | Small templates, font/layout validation and temporal tracking | Can grow into a brittle CV system if every screen is special-cased |
| B Graphics-assisted variant | O1 | Some tile/sprite reading avoids pixel recognition | Viewport/display validation and semantic interpretation | Not O0; full tile maps can reveal offscreen material |
| C Screenshot plus allowlisted resources/display extraction | O1 comparison alternative (resources approved) | Reduces repeated menu navigation, OCR and large prompts | Narrow decoder/projection, mode cues, VLM fallback, leakage tests | ROM coupling and disclosed information-access advantage |
| D Display-only hybrid | Narrow O1 alternative | Graphics helps text without broad resource feed | Context-gated current-screen projection | More menu actions; may require more code than C |
| **E Minimal hybrid + position + on-demand resources** | **Approved O1-NAV policy** | Verified map-local position avoids inventing visual localization when navigation is primary | Three-field ROM adapter, display/resource projector, learned spatial memory | Position data is privileged and still requires transition validation; no collision or map knowledge |

The **approved project policy** is O1-NAV; this does not demonstrate that its implementation is cheapest or reliable yet. Implement one compact observation path, not A through E as full parallel frameworks. Preserve a small screenshot/VLM O0 evaluation fixture to measure the effect of privileged navigation. Local display decoders or model calls should be added only when a real task needs them. If the three-field reader cannot be validated, return unknown and review the design rather than silently broadening read access.

### Initial extraction cascade

1. Capture immutable evidence and identity; verify policy and renderer freshness.
2. Run cheap relevant region checks for change and familiar layout. Do not interpret unchanged pixels as automatic readiness.
3. Decode a recognized display region with a validated decoder; read requested allowed resources through a narrow adapter.
4. Use a VLM on the raw frame, optional previous frame and relevant crop when layout, meaning or text remains uncertain.
5. Return unresolved fields as unknown. Cache only facts whose frame, scene, context and decoder identity still apply.

The minimal implementation can start at steps 1 and 4. NumPy/Pillow are sufficient candidates for copying, cropping and basic differences. Add OpenCV only when matching/alignment primitives save real work; its template matcher is documented, but no Pokemon accuracy is established. A general OCR engine is a challenger, not a required dependency. [S13, S14]

Jev and model orchestration are Stage 05 decisions. If the feed supplies compact text, a text decision model can consume it, but that does not solve perception. A VLM call followed by Jev at every primitive may add latency without reducing vision cost.

## 6 Reading dialogue from what was displayed

### What source inspection establishes

The disassembly contains a character map and text drawing routines. It declares a 20-column by 18-row screen-tile buffer named `wTileMap`. Text rendering includes character placement/delay, page/scroll operations, prompts and button waits. These facts make narrow display decoding plausible. They do not establish that an arbitrary PyBoy tile ID can always be converted to a character. [S7-S9]

The simplest safe distinction is between **displayed glyphs**, **the game's screen buffer**, and **a script to be printed later**. Only the first is visible evidence. A screen-buffer read is an O1 candidate requiring synchronization checks; reading script pointers/ROM strings to obtain future pages is outside the proposed feed.

### Candidate decoding paths

| Path | Method | Validation and failure behavior |
|---|---|---|
| Screenshot glyph matching | Locate familiar text region; match its rendered glyph cells against a small font atlas | Works under O0 if templates are pixel-derived; unknown glyphs stay unknown; test incomplete characters and layout shifts |
| Visible tile decoding | Locate displayed text cells through background/window selection, viewport and font context; map validated tile/glyph identities to characters | O1; reject cells not supported by current display evidence; never assume tile identifiers equal encoded text bytes |
| `wTileMap` adapter | Read only validated current-screen cells using a ROM-matched profile, then compare against the actual image | O1 extension; can be ahead of the rendered display or stale; disable on disagreement; not required if tile/pixel path is smaller |
| VLM crop reading | Supply raw frame plus identified text crop when necessary | Useful general fallback; verify decision-critical option strings, preserve ambiguity and actual evidence |
| General OCR | Crop/scale/configure a maintained OCR engine such as Tesseract | Benchmark against the fixed-font and VLM baseline; installation and tuning must earn their cost [S14] |

Start with the screenshot/VLM path and prototype just one narrow local decoder. Prefer whichever of pixel glyphs or visible tiles proves smaller and more reliable. Do not build all of them and retain three competing text sources. The screen-buffer adapter is a contingency if its implementation is demonstrably simpler, not a mandatory memory reader.

### Encoding and viewport hazards

Character bytes, PyBoy unified tile identifiers and pixels are separate representations. Font loads and hardware addressing affect their relationship. The character map also includes special glyphs and multi-character tokens, so decoding cannot be a naive ASCII offset. Select the declared language/profile; do not apply an English mapping to an unverified ROM. [S3, S5, S7]

Background and window are larger hardware maps than the displayed region. PyBoy provides per-scanline scroll/window positions; a single top-left offset may not describe an effect or transition. Reconstruct only the recognized stable text region and fall back to the final screenshot when uncertain. Reading a whole map, or an unused shadow buffer, can expose cells not shown to the player. Avoid implementing a second full graphics renderer merely to get text. [S2-S4]

The display may show only a partial line while printing. Output the captured visible prefix and completeness status; do not append text from a remembered script. Retain raw recognized cells/crop for debugging, with normalized text as a separate field. Whitespace, line boundaries, accents, names and special tokens should not be silently lost.

### Dialogue page tracking

Track a short-lived text session. Each record has an observation reference or frame interval, raw/normalized text, region, extraction method, completeness and any missing/gap indicator. A page ID is a local sequence number; it is not a game text-script ID.

While characters appear, update the current record rather than treating every added character as a new page. Finalize a record when later evidence supports an advance, scroll, replacement or dialogue closure. Use overlapping lines when text scrolls; preserve snapshots if deduplication is uncertain. Two identical text pages separated by an observed advance are different occurrences. Do not deduplicate all equal strings across a conversation.

If sampling missed an interval, report a possible capture gap. A later complete-looking page does not prove earlier dialogue was captured. A helper may return only observed pages in order, with terminal reason and gaps; it cannot reconstruct a transcript from the final screen. Stage 04 controls how frequently to sample and when to press A.

## 7 Modes readiness and change events

### Small vocabulary

Use a small primary mode plus relevant optional detail. A battle can contain text or a choice; making every combination a separate enum creates needless complexity.

| Primary mode | Meaning | Useful optional detail |
|---|---|---|
| `overworld` | Recognized exploration scene | Player/scene motion, interaction candidates |
| `dialogue` | Dialogue layout is visible | `printing`, `awaiting_advance`, `undetermined` |
| `choice` | Recognized options requiring a decision | Labels, visible cursor, complete/partial list |
| `menu` | Nonbattle menu or naming UI | Menu kind, visible entries, cursor, scroll evidence |
| `battle` | Recognized battle scene | Text/menu/choice/animation subview |
| `transition` | Strong evidence for active scene/graphics change | Settling or loading hypothesis |
| `unknown` | Evidence insufficient or contradictory | Candidate modes and reason |

Mode is derived even if its input came from a precise tile read. Include the supporting region/frame and method. An enum value does not imply that all buttons are accepted. Use `actionability = interactive | busy | unknown` as an optional hypothesis with a reason; do not expose an unsupported `directional_input_allowed = true` guarantee.

### Dialogue readiness

Source distinguishes button waits with a down-arrow from waits without one; the arrow can blink. Therefore absence of an arrow does not establish “still printing,” and its presence alone does not authorize confirming a choice. [S8, S10]

Combine observed character changes, stable readable text, prompt history, layout and interaction context. Use a longer observation interval through Controller if needed. Page stability is evidence of no recent printing, not proof that a script is waiting for a button. Audio/animation pauses and unknown layouts remain possible. When cues conflict, return `undetermined`.

Do not read CPU program counters, text script positions, input-ignore flags or future commands to manufacture universal readiness under the proposed O1 policy. If such instrumentation becomes necessary, record a separate policy amendment; “read-only” is not sufficient authorization.

### Menus and choices

Expose the visible labels and selected label when known, with the choice/menu instance ID and evidence frame. For a partial scroll window, include `visible_entries` and unknown total count. Absolute inventory index can be supplied only if the approved source and active list semantics establish it.

RAM menu indices are context-dependent and may retain old selections. They are not the initial baseline. Prioritize the displayed cursor; if labels are legible but the cursor is not, return `selected = unknown`. Stage 04 may inspect or make a bounded cursor movement under an authorized selection routine, but Environment never chooses YES by default. [S9]

### Minimal identity and naming handling

For a naming keyboard or similar modal menu, return the **visible keyboard cells, edit buffer and cursor only when those can be read reliably**. Do not invent a new keyboard API, assume the cursor is on a particular letter, or treat name entry as ordinary dialogue. Stage 04 owns button navigation, confirmation and interruption budgets. For NPCs and buildings, local appearance templates can produce **candidates**, not semantic IDs; the Agent is responsible for meaning and long-term entity tracking. Implement a specialized matcher only if tested interactions actually require it.

### Event vocabulary

Useful candidate events are `display_changed`, `text_updated`, `text_page_replaced`, `choice_appeared`, `mode_changed`, `scene_changed_candidate`, `player_motion_candidate`, `resources_changed`, `capture_gap`, `evidence_conflict` and `observation_invalidated`.

Each carries before/after references, relevant region, source and observed/derived status. A changed screenshot alone should emit `display_changed`, not confirmed movement. A `scene_changed_candidate` can be false during menu overlays or battle effects. The Controller interprets whether an action completed or was interrupted.

## 8 Spatial observation and semantic places

### Coordinate systems must remain distinct

| Coordinate | Source | Meaning |
|---|---|---|
| Screen pixels | Image or allowed graphics API | Local point in the current 160 by 144 frame |
| Graphics tile cells | Rendering grid | 8-pixel graphics units; not automatically game movement cells |
| Relative navigation cells | Estimated from experienced movement | Agent-defined local map with uncertainty |
| **Game map coordinates** | **Approved O1-NAV read-only `(map_id, x, y)`** | ROM-specific position within one map; numeric ID, not a place name |

Use screen origin at top-left, x right and y down for visual fields. If a field uses another convention, name its units explicitly. Do not divide every screenshot coordinate by a guessed tile size and call it a global location. Confirm movement-cell scale and player anchor in calibration.

For approved O1-NAV runs, use validated `(map_id, x, y)` as the **primary spatial reference**, and visible scene changes, landmarks and interaction results to interpret context. No visual SLAM or global coordinate reconstruction is required. Screen pixels and graphics registers remain useful for locating *visible targets* such as an NPC, sign or doorway, not for rediscovering current global position. O0 comparison runs may need relative displacement from scene alignment; this must not leak into the main O1-NAV contract as a mandatory second navigation system.

Environment returns confirmed map-local position tuples or `unknown` plus optional visual scene cues. Controller compares before/after confirmed tuples to report position changes. Agent memory decides which explored edges/routes to update. A stationary tuple after an attempted move does **not** establish a permanent wall: facing changes, scripts, transient NPCs and ignored input remain possible.

### Doors and rooms

Visible doorway shapes become entrance candidates. An observed transition after an action supports an edge between local places; later observations may identify an interior or exit. Preserve the actual entry/exit locations and direction when known. A menu opening or palette fade alone cannot confirm a new room.

Maintain a small learned place graph and per-map explored paths in Agent memory, **keyed by numeric `map_id` where validated**, including known entry/exit coordinates and learned connections. Label an unfamiliar interior provisionally; even an exact numeric ID does not convey its name or function. A building can be learned as a Center from signs, nurse/interior appearance and healing interaction; a Mart from signs and observed buy/sell interactions. NPC candidates should be linked across encounters by appearance, position, dialogue and history; generic OAM/tile IDs do not mean “Mom,” “Rival” or “Oak.” Learn a semantic identity only when supporting evidence exists. Avoid a manually indexed encyclopedic NPC/building lookup.

Reading a **current numeric map ID** is approved. Translating it through game-source constants into `OAKS_LAB`, consulting warp destinations, loading full map object coordinates, or using collision tables is **not** approved and would require a new policy review. A semantic place name must come from gameplay evidence or declared permitted prior knowledge; never disguise a developer-supplied route map as exploration under K1.

### Center detour implications

Before travel, refresh the resources actually needed by the healing decision. During travel, local evidence checks can be cheap and unfamiliar scenes can trigger VLM interpretation. After healing, capture current resources or UI evidence; a past visit does not prove healing occurred now. A blackout or unexpected transition invalidates localization and may change the resume point. Reverse navigation uses known traversable connections, not reversed button history. Stage 05/06 owns the task suspension and path planning.

Because numeric map/position reads are already owner-approved, do **not** build visual SLAM to re-solve location in the main policy. Validate the three-field reader first; if it fails, use bounded image/context evidence and report the limitation. Collision or full-map introspection remains disallowed without a separately approved change.

## 9 Player resources battle and progress evidence

### Player resources

Resource observations remain on demand. Under the owner-approved `AM03-05` projection, read only the specifically requested, permitted fields at a coherent frozen-frame boundary, normalize them and include source identity. In O0 or display-only O1, parse visible subsets and retain earlier inspections in Agent memory with their age. Do not pretend a cached inventory or party is refreshed because a new overworld screenshot arrived.

Normalize species/item/move IDs using a ROM-matched mapping, not an assumption that internal IDs are Pokedex numbers. Convert only fields whose encoding is verified. The source constants distinguish PP count bits from PP-Up bits; a raw PP byte must not be presented unchanged as visible remaining PP. Invalid values produce a reader error/unknown, not a “repaired” plausible Pokemon record. [S6, S12]

Context matters even with live RAM. Battle-specific player stats/status may differ from persistent party records; do not label a party read as the exact current battle view without verifying synchronization. Request the displayed active battler evidence where necessary. During an unresolved transition, invalidate affected resources if the adapter cannot establish a consistent state. New errors must not silently trigger broader raw memory reads.

### Battles

Supply only visible opponent identity, level, displayed bar fraction and messages/moves revealed so far, with history kept by the Agent. Exact enemy HP, hidden moves, trainer roster, damage RNG and AI choice are not O1 fields. Include player move menu/PP as actually displayed or under the approved player-resource adapter. A general type table is K1 prior knowledge; the opponent's unseen move set is not an observation.

Differentiate battle menu, message, choice and animation within the battle context. A text box during battle must not cause overworld dialogue logic to resume navigation. If the mode is uncertain after a battle ends, return that uncertainty rather than assume the player is back at the expected route position.

### Milestones

Starter acquisition can have observed evidence such as received-Pokemon text and current party, but distinguish the kinds of evidence. Brock victory needs visible victory/badge evidence or independent verifier confirmation as defined in Stage 07. A successful controller return is not milestone proof. Diagnostic event flags may verify a run after completion without entering its observation stream.

## 10 Candidate observation contract

These are semantic candidates for Stage 08 reconciliation, not a finalized JSON Schema or mandate to use Pydantic. Ordinary dataclasses/dictionaries can carry the initial contract. Avoid wrapping every scalar in a large metadata object; group related fields sharing a source and capture frame.

### Request and response behavior

| Candidate request field | Meaning |
|---|---|
| `expected_ref` | Stage 02 run, epoch, observation and frame identity; reject obsolete context |
| `groups` | Small named set such as `display`, `navigation`, `local_scene`, `party_summary`, `bag` |
| `include_image` | Return/reference the already captured image for the current frame |
| `compare_to` | Optional compatible earlier reference; never another timeline epoch |

The request does not accept raw addresses, arbitrary executable readers or a new policy tier. Policy comes from immutable run configuration. Asking for an unsupported/disallowed group returns a structured reason; Environment cannot grant access dynamically.

| Response part | Required behavior |
|---|---|
| Identity | Run ID, timeline epoch, observation ID, capture frame, policy/profile revision |
| Evidence | Immutable raw frame reference/hash, rendered frame identity; references for any structured capture |
| Display | Mode hypothesis, text/menu/choice information if requested and supported |
| Resources | Only requested approved groups; per-group capture/source/status |
| Navigation | Approved `(map_id, x, y)` plus capture/source/profile and valid or uncertain status; no semantic name or extra RAM fields |
| Changes | Optional referenced events, with inference qualified |
| Missing or issues | `not_requested`, `unavailable`, `unsupported`, `policy_denied`, `unreadable` or `conflict` with a useful reason |

Use `observed` for raw evidence, `decoded` for a deterministic conversion, and `inferred` for semantic interpretation. Quality is separately `complete`, `partial`, `ambiguous` or `invalid`. Freshness is separately `current` or `stale`. Do not turn “decoded” into “certain”: a decoder can operate with the wrong profile.

Numeric confidence is optional and meaningful only if its method/calibration are documented. Otherwise retain supporting facts, candidate alternatives and an uncertainty reason. Two agreeing model calls are not independent confirmation of a visual fact.

### Illustrative response fragment

```json
{
  "ref": {"run_id": "R", "timeline_epoch": 3, "observation_id": 42, "frame_count": 1200},
  "policy": "O1-NAV_allowlist_v1_2",
  "image_ref": "frames/000042.png",
  "display": {
    "mode": "choice",
    "menu_instance": "choice_6",
    "visible_entries": ["YES", "NO"],
    "selected": null,
    "selected_status": "unreadable",
    "source": "visible_glyph_decoder_v1",
    "evidence_frame": 1200
  },
  "navigation": {"map_id": 3, "x": 12, "y": 8, "status": "current", "source": "approved_position_reader", "evidence_frame": 1200},
  "groups": {"party_summary": {"status": "not_requested"}, "bag": {"status": "not_requested"}, "money": {"status": "not_requested"}},
  "issues": ["Choice labels recognized but cursor not located"]
}
```

This is illustrative data, not an observed screenshot, verified coordinate read or actual run. The important behavior is that recognizable options do not imply a known selection. Stage 04 cannot convert null to the first option and confirm it.

### Capture and caching invariants

1. Runner does not tick during a frozen capture. Copy screen and requested values, label their actual capture frame, and verify render freshness. Same nominal frame does not excuse display-buffer lag; test it.
2. Do not mix a newer RAM read with an older image and label the bundle coherent. If a source is not rendered/current, report it and recapture at the next authorized boundary.
3. Reinterpreting the same frozen evidence can produce a new derived view, but its reference must still identify the original evidence and frame. A new observation ID is not proof of new game information.
4. Cache keys include epoch, policy, ROM/reader/decoder revision, relevant image region/content and active context. A text decode cache may reuse unchanged glyphs; a semantic decision must also consider goals and memory in Stage 05.
5. Clear temporal comparisons at restore, mode handoff or epoch change. Persist required extractor history with coordinated checkpoints, or mark it reset and rebuild it before claiming continuity of a dialogue transcript.
6. Resource history is invalidated conservatively after battles, item use, purchases, catches, healing or uncertain state changes. A new permitted live read can refresh it; a screenshot of the overworld cannot.
7. Position readings must be coherent with run/epoch/frame and validated scene context. Reject invalid profile, ambiguous mid-warp tuple or inconsistent map/coordinate transition; do not mix a previous map ID with a new X/Y.
8. Retain native raw evidence for new pages, choices, transitions, ambiguity and failure; avoid full-resolution duplicate output at every polling frame. Stage 07 sets retention and recording policy.

## 11 Worked observation sequences

The following are expected sequences to validate, not real captured traces or transcripts. Frame labels are relative ordering only. Stage 04 supplies the actual waits and pulses.

### A Mom dialogue changes over time

| Observation | Evidence to retain | Observation result | Controller or Agent implication |
|---|---|---|---|
| A | Dialogue border and growing text prefix | `dialogue/printing`; partial text | Continue bounded no-input observation |
| B | Readable text stable across actual later frames; prompt seen in context | Candidate `awaiting_advance`; page record with evidence | Controller may advance one page under current authorized action |
| C | Arrow absent in one frame, text unchanged | Retain prompt history; no inference that dialogue ended | Do not issue extra A solely to compensate for blink |
| D | Text scroll/replacement after press | Finalize previous occurrence; begin next record | Record ordered captured content |
| E | Dialogue closes or a choice appears | Closed session or `choice` with visible options/cursor status | Stop helper at boundary; hand result back |

**Stop/inspect evidence:** Unknown glyphs in a decision-critical word, contradictory cursor/layout cues, or an unobserved interval that may have crossed a choice. Return incomplete transcript or uncertainty. Do not search the ROM for Mom's expected lines to fill the gap.

### B Oak alternates movement and text

| Observation | What is justified | What is not justified |
|---|---|---|
| A NPC approaches after player action | Scene motion; scripted-movement hypothesis | “Ready for walking” because no text box exists |
| B Text begins | Dialogue visible; partial or readable text | Continuing a wait-for-lab routine while ignoring text |
| C Dialogue ends and motion resumes | New local scene-motion evidence | Reusing old input readiness or queueing navigation |
| D Fade/new interior appears | Transition candidate, then new scene evidence | Confirming exact hidden map ID under O1 |
| E More text appears in interior | New/current text session | Claiming the whole cutscene is finished from the map-like image |

The inspected game source supports scripted movement during the opening. The observer still handles general motion/dialogue transitions rather than reading an Oak-specific script counter. [S10, S11]

### C A movement action goes downstairs

Keep before/after frames, player/scene evidence and any intermediate transition samples. Facing-only, scene displacement and a new room are separate interpretations. Under approved O1-NAV return a normal scene-change candidate plus before/after **validated** map/position tuples when available. An in-progress warp may make the intermediate coordinate tuple transitional/unknown; only a confirmed later tuple should enter navigation memory. O0 comparison runs use visible scene evidence only.

The Controller should return a normal transition interruption instead of asserting one-tile motion. If a menu or flash could explain the change, retain ambiguity. If the new scene cannot be classified within the bounded action, return unknown and the last evidence. Environment cannot resolve it by issuing Down itself.

### D An ambiguous yes/no choice

Visible YES/NO labels, an unreadable pointer and an incomplete surrounding prompt are enough to detect a decision boundary, but not enough to select. Return `choice`, labels with extraction quality, unknown selection and partial prompt. Request a better interpretation/crop of the same raw evidence if useful; if a later frame is needed, Controller waits under a finite budget. If ambiguity persists, stop with evidence. Do not accept the apparent default or infer the question from expected story progress.

### E Healing detour with stale resources

Agent memory contains a previously inspected healthy party. A new battle occurs; that record becomes stale. Under the owner-approved O1-NAV resource policy, an implemented and validated reader can refresh requested player values without menu traversal. Under O0/display-only O1, open and inspect relevant screens. After the nurse interaction, verify new values/evidence rather than mark healed from the routine name. Local route/place evidence is invalidated if an unexpected transition or blackout occurred. Agent memory owns the revised task and resume location.

### F Learned route resumes after a wild encounter

Before interruption, Agent memory stores a target such as "return to the previously identified Pokémon Center" and an explored sequence of map/coordinate nodes; the current tuple is `(map_id, x, y)` without a semantic label embedded in Environment. A wild battle interrupts movement. Environment reports the battle mode with position `transitional`/`unknown` if it cannot validate it. Controller stops its route helper and returns the interruption. Agent suspends the travel task, resolves the battle, requests a fresh confirmed position, then resumes from the learned graph or replans if the location differs. **No** collision map, hidden destination data, preloaded route or automatic battle resolution is supplied by Environment.

### G Naming screen and novel NPC/building

Naming is a `menu` or `choice` context containing an on-screen keyboard, not ordinary dialogue. Environment supplies recognized visible characters, cursor if validated and uncertainty; Controller handles bounded button navigation, and Agent decides whether/what to name. A novel sprite or building may be observed as `entity_candidate`/`entrance_candidate` with appearance/position evidence. The Agent assigns semantic identity only after dialogue, signage, interaction or repeated observation supports it. Exact map ID identifies the current *map*, not a character or building role.

## 12 Comparison experiment and selection gate

**Purpose:** Decide the least complex credible observation treatment, not prove full-game autonomy from a few images. This is a test plan; no numeric performance results are asserted.

### Corpus and split

Capture paired short sequences from declared copied checkpoints using the actual ROM hash, candidate PyBoy 2.9.0 or the accepted alternative, selected render mode, text settings, palette and runtime. Calibrate the allowlisted coordinate reader against observed movement/known checkpoint transitions before using it as navigation evidence. Include native screenshots at relevant boundaries. For an O1-NAV/O0 comparison, record structured sources separately so O0 never receives them.

Cover: turn versus step; wall and moving NPC; camera scrolling; stairs and door entry/exit; **map-local X/Y increment and map ID change**; Mom text printing and scrolling; prompt blink phases and no-arrow waits; Oak mixed sequence; yes/no and naming keyboard; bag scrolling; party summary/stats; battle message/menu/animation/end; Center and Mart interpretation; NPC identity learned after dialogue; interruption and route resume; unfamiliar/ambiguous or blank transition frames. Add resource updates from actual battles/healing/item use when those tasks become available.

Human labels state mode/context, visible text and completeness, cursor, visible object/entrance boxes, actual observed displacement, scene continuity and decision-critical boundaries. Use a privileged verifier separately for ground truth where necessary; it cannot label unseen text as visible. Record any label ambiguity and adjudication.

Split by whole sequence/session/checkpoint context, not randomly by adjacent frames. Adjacent frames from one conversation must not appear in both tuning and held-out sets. Hold out layout/scene variants where practical and keep palette/text-speed variations explicitly identified. Stage 07 determines sample sizes and confidence reporting; do not borrow an arbitrary accuracy target from the October proposal.

### Treatments

| Treatment | Fixed comparison conditions | Distinct variable |
|---|---|---|
| A | Same images/tasks, controller protocol and permitted K1 knowledge | Direct VLM observation interpretation |
| B | Same O0 inputs and tasks | Small pixel/glyph/region checks, VLM fallback |
| C | Matched states, controller goals and model policy where possible | **Approved O1-NAV current map ID/X/Y and on-demand filtered player-resource feed** |
| D, optional | Same core tasks and disclosure | O1 without coordinates, to quantify the value of navigation reads |

Compare offline extraction first. Then use closed-loop short tasks, because low per-frame error can still produce repeated control mistakes. Changing model and observation policy simultaneously confounds the result; run a matched model comparison or report the difference explicitly. Include rejected observations, abstentions, retries and failed tasks rather than reporting only readable frames.

### Measurements

- Text character/page accuracy and exact decision-critical option/quantity recognition; missing or merged pages; false completeness claims.
- Mode/cursor confusion, especially choices treated as plain text; coverage/abstention and accuracy on accepted predictions.
- Motion/transition false positives; **correct map ID/X/Y readings and transition coherence**; learned-route recovery after encounters and scene changes.
- Player-resource agreement with approved UI/state ground truth, context synchronization and stale values incorrectly presented as current.
- Requests, text/image tokens, returned billing when available, local CPU time, wall latency and fallback frequency. Do not estimate image-token cost from PNG bytes alone.
- End-to-end completion rate, expensive model calls, interventions and total cost per successful opening task or healing detour.
- Implementation burden: actual changed source lines, tests, nontrivial dependencies and installation work; count custom lookup/profile maintenance.

### Recommendation-selection rule

1. Reject any treatment with source-policy leakage, mutable borrowed evidence, unseen-text reconstruction, hidden choice confirmation or a silent unknown-to-overworld fallback.
2. Have Stage 07 set a predeclared reliability/coverage criterion for held-out extraction and the closed-loop scenarios. A policy returning unknown on everything has no usable coverage, even if it never makes a wrong claim.
3. Compare eligible treatments by total cost and wall time per successful task, plus measured implementation/maintenance burden. Prefer the simpler implementation when differences are small relative to measurement uncertainty.
4. O1-NAV is the **owner-approved main research policy**. If O0 performs equally well with materially less implementation work, report that result as a recommendation to revisit policy; do not silently change the approved run. If position reads are unreliable, fail closed and test a narrower fallback. Expanded O2 instrumentation requires a fresh owner decision.
5. If no treatment meets the gate, identify the failing capability and revise it. Do not declare the cheapest failed run a successful architectural choice or conceal an information-policy escalation.

### Concrete validation register

| ID and hypothesis | Inputs and procedure | Evidence and interpretation | Owner and fallback |
|---|---|---|---|
| ENV-T01 Frozen evidence stays immutable/current | Copy rendered image and requested values; advance Runner later; compare retained bytes/frame IDs; test after render-skipped interval | Old frame unchanged; current capture actually rendered; no mixed frames | Stage 02/03; force a valid render boundary and copy |
| ENV-T02 Visible glyph decoding matches displayed content | Screenshot/text-region corpus with both layouts, partial text and profile variants; compare pixel/tile adapter with labels | Exact critical glyphs or explicit unknown; inspect display-buffer lag | Stage 03; VLM/pixel fallback, disable bad profile |
| ENV-T03 Readiness handles blink and no-arrow waits | Sequential text clips at varied text speeds; include pauses and choices | No universal arrow/stability shortcut; usefulness and false-ready rate reported | Stage 03/04; conservative unknown, later bounded observation |
| ENV-T04 Capture preserves page order and gaps | Multi-page/scrolling clips plus deliberately missing intervals and repeated identical lines | Ordered observed pages; no global string dedup; gaps marked | Stage 03/04; retain raw snapshots, reduce helper scope |
| ENV-T05 Choices/cursors remain context-sensitive | YES/NO, naming, start menu, scrollable list, unreadable pointer and stale-menu-variable cases | Correct visible list/selection or explicit unknown; no default confirmation | Stage 03/04; stop selection and inspect |
| ENV-T06 Motion distinguishes turn, camera and obstruction | Paired overworld sequences with orientation, camera scroll, NPC and wall; compare confirmed O1-NAV tuples | Distinguish tuple change from facing/no movement; uncertain cases not permanently marked walls | Stage 03/06; bounded reobserve, no collision oracle |
| ENV-T07 Scene and semantic place inference survive interruptions | House/stairs/doors, map ID changes, similar rooms, battle and Center/Mart interactions | Numeric map ID correctly captured; place meaning must be learned, not read from constants | Stage 03/05/06; reinspection and learned graph |
| ENV-T08 Owner-approved resource projection is normalized/current | Request party/bag/money **without opening menus** on pinned ROM; compare independent UI/fixture truth, packed PP, species/item IDs, invalid reads and battle/heal changes | Only allowed values; correct context synchronization, no invented empty party/bag or stale-as-current values | Stage 03/06; inspect menus or omit unsupported subfield |
| ENV-T09 Battle/progress evidence remains limited | Battle screens, revealed moves, item acquisition and badge evidence | No hidden opponent stats/flags in observation; correct source of milestone claim | Stage 03/07; independent post-run verification |
| ENV-T10 Restore/handoff invalidates temporal caches | Capture text and resource history, restore/takeover, then attempt old comparison | Epoch mismatch rejected; no transcript or localization from different timeline | Stage 02/03/05; reset extractor state explicitly |
| ENV-T11 Source-policy negative tests catch indirect leakage | Request arbitrary addresses/disallowed groups and hidden DVs/stat experience/enemy data; put hidden canaries in test-only snapshots; inspect outputs, exception text, artifacts and model context | Approved resource and navigation fields survive, but hidden canaries/privileged labels never enter gameplay outputs; any leak is hard failure | Stage 03/07; narrow capture allowlist and adapter |
| ENV-T12 Extraction comparison | Held-out sequences; A/B/C with fixed inputs and declared settings | Accuracy, abstention, latency, usage and code burden all reported | Stage 03/07; retain simplest passing treatment |
| ENV-T13 Closed-loop cost benefit survives control | Opening and Center-detour tasks with same goals/controller and declared observation treatments | Completion/cost/loops, failures included; extra models justified empirically | Stage 04-07; remove ineffective extractor/model layers |
| **ENV-T14 Position adapter accuracy and transition coherence** | Validate selected ROM/profile against independently observed short moves, stairs, warp/map connections, encounter, restore and fade | Correct `(map_id,x,y)` at stable frames; transient/invalid reads marked unknown; no mixed-map tuple | Stage 02/03/07; disable position reader on mismatch |
| **ENV-T15 Learned identity, long-route and interruption recovery** | Novel NPC, Center/Mart discovery; traverse known multi-map route, interrupt with battle and resume | Agent memory learns meaning/edges; observed post-battle tuple supports recovery; no preloaded names, map graph or collision | Stage 05/06/07; resume/replan, not auto-label |

These protocols extend Stage 02 RT-T02-T05/T08/T12 rather than duplicate separate harnesses. They require later actual fixtures and owner-set spending limits. This stage authorizes no paid calls or gameplay mutation.

## 13 Adversarial review and upstream amendments

The lead researcher also performed the reviewer role. The following challenges changed or qualified the proposal; none is recorded as experimentally resolved.

| Challenge | Review finding | Resulting constraint or fallback |
|---|---|---|
| “Pixels alone are always simpler” | Direct VLM is simplest to start, but repeated exact reading/localization can dominate work | Keep it as the cheapest implementation challenger; compare total successful-task cost |
| “Read-only party means UI-equivalent” | Library record contains hidden fields and may have setters | Explicit projection, no raw wrapper object; hidden values forbidden |
| “Graphics helper collision is just visual” | Source consults RAM collision data | Classify as extended O2, excluded from O1-NAV |
| “Tile IDs solve dialogue” | Encoding, loaded font, viewport and display synchronization remain | One tested narrow decoder; screenshot evidence and fallback |
| “No arrow means wait” | Game source includes button waits without arrow | Temporal/context evidence; unknown readiness remains allowed |
| “Map changed, so old action failed fatally” | Normal transitions are part of navigation | Observation event and normal Controller interruption |
| “Stable text equality proves same page” | Same words can recur and line scrolling can overlap | Occurrence IDs, observed advancement and capture-gap markers |
| “Capture all frames and all RAM to be safe” | Adds output/storage cost and leaks information | Relevant event evidence and allowlisted requested sources |
| “A restricted hybrid feed is obviously best” | O1-NAV adapter/viewport maintenance may outweigh saved calls | O0 may still be cheaper; report result without silently changing approved navigation scope |

### Amendments to carry into integration

**AM03-01, Level B clarification of Stage 02:** Treat `party`, `inventory` and `money` as restricted read operations through a narrow adapter. Their **filtered on-demand access was subsequently owner-approved by AM03-05 (4 Nov 2026)**; the wrapper is not itself read-only, and raw party payloads are not approved. Affected: Stage 02 API matrix; Stage 04 capability access; Stage 08 source allowlist. No change to gameplay mutation prohibition.

**AM03-02, Level C owner-approved navigation decision (3 Nov 2026):** Extend the existing restricted-hybrid research candidate to `O1-NAV` by allowing **only** read-only current `(map_id,x,y)` **as navigation fields**. Narrow visible display data and UI-equivalent player resources retain separate source restrictions; player-resource access was later expressly authorized by AM03-05 on 4 November 2026. Keep collision, warp destinations, NPC/object map metadata, map-name lookup, hidden-state fields and RNG excluded. The owner approved this information boundary; an actual ROM-specific reader must still pass ENV-T14 before gameplay reliance. All comparative O0 runs remain screen-only.

**AM03-03, Level B contract refinement:** A scene, text or menu can be observed while actionability remains unknown. Avoid inheriting a mandatory universal `input_allowed` field from earlier scripts. Stage 04 must define how an uncertain actionability result terminates or triggers bounded reinspection.

**AM03-04, Level B capture refinement:** Stage 02's same-frame snapshot needs rendered-frame identity and explicit copying, plus invalidation of extractor temporal state on restore. The existing Runner ownership/epoch principle is retained.

**AM03-05, Level C owner-approved resource-access decision (4 Nov 2026):** In addition to the AM03-02 navigation tuple, permit on-demand read-only **current player-owned party, bag/inventory and money** through the filtered projection in §4. Menu opening is **not** required for these requested reads. No additional hidden Pokémon attributes, enemy state, world geometry, mutable wrapper access or arbitrary RAM values are approved. Actual fields/synchronization must pass ENV-T08 and leakage tests ENV-T11. Affects Stage 02 Runner capture policy, Stage 03 Environment, Stage 04 observation use, Stage 05/06 resource-aware decisions, Stage 07 tests and Stage 08 master architecture. This entry replaces the v1.1 duplicate navigation amendment named `AM03-05`; navigation approval remains documented under AM03-02 and D03-04.

## 14 Decision and open-question handoff

Append these entries to the integrated registers during Stage 08; do not create a conflicting replacement register from incomplete history. No standalone decision/open-question register was present in the listed project research files; this stage uses the embedded entries and handoffs from Stages 00-02.

| Decision | Status and rationale | Alternatives and evidence | Impact, validation and owner |
|---|---|---|---|
| D03-01 Use compact observations with raw evidence and per-group source/freshness | Proposed; supports diagnosis without per-scalar schema bulk | Monolithic JSON or raw images only; Stage 01 requirements and S2 | Stage 03/04/05/08; ENV-T01/T10; architect |
| D03-02 Use `O1-NAV` as combined permitted baseline | **Owner approved map ID/X/Y on 3 Nov and filtered on-demand party/bag/money on 4 Nov 2026**; frames are optional/on demand | O0 and O1 without navigation are declared evaluation comparisons; S15-S17 | Reader accuracy pending ENV-T14; Stage 08 integrates; owner |
| D03-03 Decode only displayed text; one narrow local extractor if useful | Proposed; prevents unseen dialogue and duplicated decoders | VLM baseline, pixel glyphs, visible tiles, optional screen buffer | Stage 03/04; ENV-T02-T05; perception owner |
| D03-04 Allow only numeric current map ID/X/Y, not broader navigation data | **Owner approved 3 Nov 2026**; map semantics/path knowledge learned in Agent | Collision, warp data, map-name constants and object roster excluded; S6/S16/S17 | ENV-T07/T11/T14/T15; Stage 05/06/08; owner |
| D03-05 Return unknown/partial/stale explicitly | Proposed behavioral requirement; preserves evidence integrity | Forced single mode and guessed text rejected | Stage 04/05; all critical cases; architect |
| D03-06 Keep spatial/quest memory in Agent | Proposed ownership boundary | Environment-maintained global map rejected initially | Stage 05/06/08; Center example; architect |
| D03-07 Defer general OCR, OpenCV and broad CV unless useful | Proposed simplicity choice | Maintained libraries are available, not yet justified | Stage 02/03/05; ENV-T12/T13; architect |
| D03-08 Permit only projected on-demand player party/bag/money reads | **Owner approved 4 Nov 2026**; request without menus; fields narrow and current | Hidden party attributes and unrequested data excluded; AM03-05 | ENV-T08/T10/T11; Stage 05/06/07/08; owner |

| Open question | Blocker and decision deadline | Smallest useful evidence | Fallback and owner |
|---|---|---|---|
| ENV-Q01 Navigation and resource *permission* settled; adapters and performance unvalidated | **Map ID/X/Y and filtered on-demand party/bag/money approved**; actual readers require calibration; evaluation declares nonvisual feeds | ENV-T08/T10/T11/T12/T13/T14 in real runs | Unknown/fallback on invalid reads, compare O0 separately; Stage 03/07 |
| ENV-Q02 ROM language/hash/profile and selected wheel | Blocks enabling ROM-specific decoders | Actual ROM metadata, pinned release source and labeled frames | Screenshot-only extractor; Stage 02/03/09 |
| ENV-Q03 Tile/pixel text decoder reliability and complexity | Blocks committing to local decoder as mandatory | ENV-T02/T04, exact critical-glyph and page evidence | VLM reading with unknown/partial qualification; Stage 03/07 |
| ENV-Q04 Readiness under blink, no-arrow waits and mixed scenes | Blocks dialogue helper acceptance | ENV-T03/T05 plus Stage 04 control calibration | Small primitive scope and bounded uncertain return; Stage 03/04 |
| ENV-Q05 Validated O1-NAV location and learned routes | Blocks route skill if coordinate mapping/transitions are unreliable | ENV-T06/T07/T14/T15 | Return unknown/relocalize by evidence; expanded access requires owner review; Stage 06/07 |
| ENV-Q06 Party/battle synchronization and packed-field normalization | Blocks affected resource fields, not all perception | ENV-T08 on actual UI/frame comparisons | Omit unsupported values or inspect UI; Stage 03/06 |
| ENV-Q07 Model/provider accuracy and actual image cost | Blocks cost claims and final model choice | Measured extraction plus short tasks and returned usage | Keep model adapter replaceable; Stage 05/07 |

### Handoff to Stage 04

Inherit the existing single Runner, bounded actions, no direct gameplay mutation and policy lock. Define a controller that consumes current mode/text/choice evidence, can interrupt on uncertainty or changed context, and returns actual captured pages and terminal reasons. `observe` must not advance time. A helper needing later frames requests them through Runner, with sampling cadence and budgets calibrated rather than copied from this report.

The controller must handle Mom, stairs, facing-only movement and Oak **whether or not** the approved position read is temporarily available, and must not require a universal readiness oracle. Where valid, use map ID/X/Y deltas as evidence for normal movement/transition results, not as proof of a completed strategic task. A random battle interrupts a route; controller returns control, and Agent uses its learned map/route memory to resume after a fresh valid position. It must not auto-confirm a choice with an unknown cursor or stale prompt, and must not use broader internal observation sources than the declared run policy. Numerical sampling/error thresholds remain Stage 04/07 work.

### Stage 03 exit gate

The owner has approved **O1-NAV numeric navigation fields and the separate AM03-05 on-demand player-resource projection**. Semantic identities and discovered routes remain in Agent memory; all other source restrictions and unresolved implementation questions stay in force. Stage 03 still requires implementation tests (particularly ENV-T08/T10/T11/T14/T15), safe uncertain results, and Stage 08 contract reconciliation. No tests are claimed passed and no coding authorization follows from this research decision.

## 15 Sources and retrieval notes

Primary sources inspected on **3 November 2026**. PyBoy live documentation identifies v2.9.0; the inspected online source was not proven byte-identical to a release wheel. The pret sources use the moving `master` branch; no commit or local ROM match was established. Implementation must record the selected source revision/profile before relying on layout, symbols, constants or normalization.

| Ref | Source | Claim supported and limitation |
|---|---|---|
| S1 | [PyBoy 2.9.0 distribution](https://pypi.org/project/pyboy/2.9.0/) | Candidate release exists; not a local installation test |
| S2 | [PyBoy Screen API](https://docs.pyboy.dk/api/screen.html) | Screen shape, borrowed buffers, viewport/scanline data; fast rendering caveats. Proposed baseline retains normal rendering |
| S3 | [PyBoy TileMap API](https://docs.pyboy.dk/api/tilemap.html) | Hardware maps, normalized identifiers and coordinates; no semantic place/object guarantee |
| S4 | [PyBoy Sprite API](https://docs.pyboy.dk/api/sprite.html) | OAM graphics attributes and visibility-test limitation |
| S5 | [PyBoy Tile API](https://docs.pyboy.dk/api/tile.html) | Tile pattern size/storage and changing graphics data |
| S6 | [Published Gen I wrapper source](https://docs.pyboy.dk/_modules/pyboy/plugins/game_wrapper_pokemon_gen1.html) | Resource record contents, setters and RAM-backed collision helper; local version/profile unknown |
| S7 | [pret character map](https://github.com/pret/pokered/blob/master/constants/charmap.asm) | Character/glyph encoding, special symbols and context-dependent graphics; no universal PyBoy-ID decoder |
| S8 | [pret text routines](https://github.com/pret/pokered/blob/master/home/text.asm) | Printing/scrolling/prompt behavior and waits with or without arrows |
| S9 | [pret WRAM declarations](https://github.com/pret/pokered/blob/master/ram/wram.asm) | Screen-tile buffer and menu/index/scroll context; no universal numeric address profile adopted |
| S10 | [pret text-script routines](https://github.com/pret/pokered/blob/master/home/text_script.asm) | Dialogue lifecycle, held-input handling and UI script context |
| S11 | [pret automatic movement](https://github.com/pret/pokered/blob/master/engine/overworld/auto_movement.asm) | Door/scripted movement and opening sequence mechanics; not agent route knowledge |
| S12 | [pret Pokemon data constants](https://github.com/pret/pokered/blob/master/constants/pokemon_data_constants.asm) | Distinct party fields and remaining-PP versus PP-Up encoding |
| S13 | [OpenCV template matching](https://docs.opencv.org/4.13.0/d4/dc6/tutorial_py_template_matching.html) | Maintained matching primitives; game-specific accuracy unmeasured |
| S14 | [Tesseract image-quality guidance](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html) | OCR depends on preprocessing/segmentation; no measured Pokemon suitability |
| S15 | [PyBoy core API](https://docs.pyboy.dk/api/pyboy.html) | Snapshot/tick ownership and documented read-only memory access; capability not proof of a tested ROM reader |
| **S16** | [pret/pokered WRAM declarations](https://github.com/pret/pokered/blob/master/ram/wram.asm) | Current map and player X/Y symbolic fields; exact ROM offsets must be verified |
| **S17** | [pret/pokered overworld logic](https://github.com/pret/pokered/blob/master/home/overworld.asm) | Uses those fields for movement and map transitions; positions can change during crossings and warps |

Some raw-source/tag URLs were not retrievable during original research; corresponding live rendered source was used where available. The owner-approved position policy was cross-checked against published PyBoy memory documentation and the original-game source, but not tested on the actual ROM. Those failures are not evidence that the capabilities are absent, and they leave release-specific verification open. No failed lookup is used as a supporting reference.

**Upstream documents reviewed:** `STAGE_00_PROJECT_CHARTER_AND_RESEARCH_SPEC.md`, `STAGE_01_REQUIREMENTS_AND_AUTONOMY_SPEC.md`, `STAGE_01_DECISION_SUMMARY.md`, `STAGE_02_RUNTIME_AND_TOOLS_SPEC.md`, `STAGE_02_DECISION_SUMMARY.md`, and the v2 commissioning pack's overview/protocol/Assignment 03. Source-file review status labels remain historical document states; this stage inherits their acceptance as recorded in the project continuation, without rewriting those files.

**No production code, repository, ROM or saved game was changed in this research stage.**
