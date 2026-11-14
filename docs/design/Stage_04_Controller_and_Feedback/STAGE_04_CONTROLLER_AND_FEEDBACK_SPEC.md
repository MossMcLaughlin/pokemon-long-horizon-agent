# Pokémon Blue Agent — Stage 04: Controller & Action Feedback

**Version:** 0.1 · **Research date:** 3 November 2026  
**Status:** Provisional domain technical specification — for owner review; not an implementation authorization  
**Upstream:** Stage 00 charter/research protocol; Stage 01 provisionally accepted (K1 general Pokémon knowledge); Stage 02 single-owner runtime baseline; **Stage 03 v1.1** with owner-approved `O1-NAV` read-only `(map_id, x, y)` and agent-owned semantic world memory.  
**Downstream:** Stage 05 Agent & Memory; Stage 06 Gameplay Skills; Stage 07 Evaluation; Stage 08 integrated specification; Stage 09 development guide.  
**Commission:** `04_CONTROLLER_AND_FEEDBACK.prompt.md` in the v2 research pack.

> **Status key:** **DOC-VERIFIED** = supported by referenced public API/source; **HISTORICAL** = previous project's reported behavior; **PROPOSED** = design recommendation; **TEST REQUIRED** = cannot be asserted until verified on the actual ROM and runtime. This report does not claim a working controller or completed emulator tests.

## 1. Purpose and executive recommendation

Research the smallest reliable way to translate an agent's intentions into legitimate Game Boy inputs and return **what occurred**, without assuming that an input press produces the desired gameplay effect. The Controller must have clear bounded execution, interruption behavior, observation provenance and no route-specific knowledge.

**Recommendation:** Keep **one ordinary Python Controller with one serialized action executor**, delegating physical PyBoy input and time advancement to the Stage 02 Runner. Begin with all eight buttons and no-input waiting; add only two initially justified state-aware helpers: `step(direction)` and `advance_one_page()`. `select_visible_option()` is the next narrow helper, contingent on reliable current menu/cursor evidence. `advance_until_boundary()` and route batching are optional later optimizations, not prerequisites for obtaining a starter. All helpers use the same small input/observe loop; none owns a separate emulator or planner.

**Central contract:** An accepted action yields a result containing a **termination reason** and **observed game outcomes**, the last coherent observation, frame interval, actions actually issued, evidence for text/pages/choices, and uncertainty. An action that encounters a battle or map transition has not necessarily failed. If a signal cannot be verified, report **unknown**, do not fill in the expected outcome.

**Information policy:** Controller may consume approved Environment observations, including `O1-NAV` current numeric map ID and map-local X/Y **when valid**. It must never consult map names, collision tables, warp destinations, NPC rosters, quest flags, RNG or hidden opponent data. The separate proposal for on-demand party/inventory/money remains subject to Stage 03 validation; Stage 04 does not expand it.

### Requirements traced from Stage 01

| Requirement | What Stage 04 establishes | Verification owner |
|---|---|---|
| `REQ-F02/F05` | All legitimate buttons, bounded wait/hold/release; no memory-write shortcuts | Stage 02/04/07 |
| `REQ-F04/F06/F07` | Context-aware action termination; truthful feedback, dialogue page/choice preservation | Stage 03/04/07 |
| `REQ-F08` | Turn-only, no motion, collision candidate and transition are distinct | Stage 04/07 |
| `REQ-F09/F18/F19` | One input writer, epoch guards, cancel/takeover/checkpoint boundaries | Stage 02/04/07 |
| `REQ-F13/F14/F16/F20/F21` | Menu interaction, battle interruption, eventual skill reuse, finite recovery | Stage 04/05/06 |
| `REQ-N01/N02/N03/N04/N06` | Minimal implementation, finite actions, source-linked logs, repeatable tests | Stage 04/07/08 |

## 2. Source findings and limits

| Source finding | Evidence | Implication | What remains untested |
|---|---|---|---|
| `PyBoy.button(input, delay)` queues an automatically released pulse; the docs illustrate release on a subsequent `tick` | **DOC-VERIFIED**, [S1,S2] | Convenient for isolated pulses, but release timing must be included in action boundaries | Exact release/event order in chosen wheel and Pokémon ROM |
| `button_press` persists until `button_release`; release is applied on a subsequent emulator tick | **DOC-VERIFIED**, [S1,S2] | An explicit press/tick/release/tick adapter is possible; it must own cleanup | Shortest reliable pulse and repeated-press edges |
| `tick(count)` advances several frames but by default renders only the last frame | **DOC-VERIFIED**, [S1,S3] | Skipping intermediate frames can miss a choice, dialogue page or mode change | Safe inspection cadence for each helper |
| `tick` can signal emulator stop (`False`) | **DOC-VERIFIED**, [S1,S3] | Stop must terminate an action rather than be converted into a no-progress retry | Actual SDL close/takeover behavior on the Mac |
| Pokémon Red/Blue text engine has waits with an arrow and waits with no arrow | **SOURCE-VERIFIED**, [S4] | Arrow absence, stable text or a timed delay alone cannot prove readiness | Current-screen decoder and readiness on the user's ROM |
| Stage 03 `O1-NAV` permits exactly map ID/X/Y | **OWNER-APPROVED POLICY**, Stage 03 v1.1 | Stronger motion evidence without access to map geometry or semantic names | Exact position reader/profile, transitions, battle-context stability |
| Earlier starter script mishandled stairs, facing, Mom and Oak | **HISTORICAL**, Stages 00–03 | Tests must reproduce different *classes* of failure; do not repair by inflating fixed counters | Reproductions in current repository and version |

**No emulator execution, ROM inspection, local source build or empirical timing benchmark was performed for this report.** Public docs are current at research time but must be matched to the exact pinned wheel before implementation. All frame values and deadlines below are parameters to calibrate, not measured Pokémon Blue constants.

## 3. Responsibilities and authority

| Component | May do | Must not do |
|---|---|---|
| **Agent / Stage 05** | Choose goals, interaction targets, choices, button-level commands if necessary; interpret results; suspend/replan | Directly touch PyBoy or presume that a tool name implies successful outcome |
| **Gameplay Skill / Stage 06** | Plan local navigation, repeat bounded actions, interrupt/resume subtask, choose battle/menu targets from agent policy | Circumvent Controller, run an unobserved macro, fetch hidden map data |
| **Controller / Stage 04** | Validate action preconditions; schedule bounded button/wait sequence; request observations during action; stop on terminal mode; assemble truthful result | Read raw memory, decide which starter or NPC matters, invent text/semantic labels, persist global map or independently advance emulator |
| **Environment / Stage 03** | Return same-frame/permitted data (mode, displayed text/choices, validated position, evidence/status) | Advance game time, choose dialogue answers, modify the world |
| **Runner / Stage 02** | Sole raw PyBoy owner; sole physical frame/input executor; freeze/copy snapshots; apply authority, epoch, budget and mode checks | Choose strategic actions or silently expand observation permissions |
| **Evaluator / Stage 07** | Use privileged diagnostic tools out-of-band for fixture setup and post-run verification | Feed hidden values into a live gameplay decision or helper |

There is **one logical gameplay writer** (Controller) and **one physical executor** (Runner). A Controller is not a model-driven independent agent; it is a deterministic, testable part of the same Python application. The Agent can decide *when* to request a richer frame; a Controller helper must still obtain the **minimal intermediate evidence needed to stop safely**. Efficient selective observation cannot mean blind execution across unknown choice or battle boundaries.

### Inherited runtime invariants

1. Every accepted action is tied to `run_id`, `timeline_epoch`, **exact current** `observation_id`, and a unique `action_id`; if stale, reject **before any tick or button event**. If a caller tries to reuse an already completed `action_id`, return its recorded result if the timeline is unchanged, rather than re-execute a side effect.
2. Only one accepted action may be executing. Runner holds input authority exclusively in `AGENT` mode and enforces the allowed read policy. Model calls on frozen observations do not advance emulated frames.
3. On normal completion, bounded cancellation or manual takeover, release any held buttons and process the release through Runner. If release cannot be confirmed because the emulator crashed/stopped, mark **physical release uncertain** and require restore/reinitialization before more gameplay.
4. A result's last observation is never a prediction: it must reference an actual capture and its source/validity. The world may be mid-transition; that is a legitimate terminal result.
5. Save/load of emulator and agent state occurs only at an action boundary with input cleanup, as specified by Stage 02. Controller does not silently checkpoint or restore to recover from a routine blocked step.

## 4. Alternative control designs

| Alternative | Benefit | Main failure mode / complexity | Verdict |
|---|---|---|---|
| **Primitive-only** (`press`, `wait`) | Fastest to implement; fully transparent | Agent must repeatedly choose pulse lengths and manage text/step edges; excessive calls | Baseline and fallback; not enough for efficient long-horizon play alone |
| **Primitives + bounded generic helpers** | Most timing/inspection performed locally; explicit handback on change | Small amount of state-aware logic, dependent on Environment quality | **Recommended** |
| **Prewritten long button macros** | Fast deterministic replay in identical setup | Drift with facing, menu selection, battle, cutscene, position, timing; hard to diagnose | Use only in labeled test fixtures, never core autonomous policy |
| **Independent navigation/dialogue LLM agents** | May abstract repeated decisions | Model latency, multiple interpretations, hidden races and memory synchronization | Reject initially; Stage 05 can revisit with evidence |

### Helper admission criteria

A helper is justified when it: (a) expresses a repeated mechanical action rather than a strategic decision; (b) has a precise authorized precondition; (c) makes measurable progress with cheap local checks; (d) stops at a declared boundary; (e) always yields observed evidence; (f) reduces total reasoning/tool overhead without obscuring failures. More code is not automatically better abstraction.

**Suggested rollout:**

- **M1 control baseline:** `press(button, hold_frames, release_frames)` and `wait(max_frames, stop_on?)` with explicit frame/observation limits; all eight buttons recognized.
- **M2 first feedback:** `step(direction)` and `advance_one_page()` based on calibrated primitives and Stage 03 mode/position/text evidence.
- **M3 only when earned:** `select_visible_option(label, expected_menu_instance)`; initially use low-level cursor presses with observations if extraction isn't reliable.
- **Later:** `advance_until_boundary(max_pages, limits)` with full transcript capture; a short generic path-following loop in Stage 06 that repeatedly calls `step`, not a Controller-owned global path planner. A naming-keyboard skill is later than basic yes/no selection unless the game start fixture requires names.

`wait` should stop on configured, **observed** changes when possible; raw timed wait remains bounded and reports the actual last state. No helper may silently upgrade unknown readiness to confirmed readiness.

## 5. Candidate action and result contract

These are **candidate semantic contracts** for Stage 08 consolidation, not production JSON Schema or mandatory Pydantic models. The initial implementation can use Python dataclasses/dicts with lightweight validation. Required/optional fields below should be pruned only with a demonstrated simpler equivalent.

### 5.1 Request

| Field | Meaning / rule |
|---|---|
| `action_id` | Unique within a run/timeline; duplicate request **must not** replay effects |
| `expected_ref` | `{run_id, timeline_epoch, observation_id, frame_count}` from latest frozen evidence; exact match required at dispatch |
| `kind` | One of `press`, `wait`, `step`, `advance_one_page`, later `select_visible_option`, `advance_until_boundary` |
| `args` | Typed small arguments: button/direction, requested target/option only when justified, no arbitrary RAM address or executable callback |
| `preconditions` | Mode/menu instance/current selection when necessary. A precondition violation returns rejection without input |
| `limits` | Positive per-action maximum frames and relevant no-progress/press/page limits, enforced by Runner/Controller; no infinite defaults |
| `observation_groups` | Minimal approved fields helpful for interpreting this action; cannot broaden run's immutable source allowlist |

**Don't turn frames into a public strategic language.** Agent and Skill normally request `step` or a dialogue operation; only diagnostics or a calibrated exception need precise low-level pulses. Runner translates Controller's chosen bounded pulses into PyBoy input events.

### 5.2 Result — termination and outcome are separate axes

| Field | Definition |
|---|---|
| `termination` | `completed`, `interrupted`, `no_progress`, `budget_exhausted`, `uncertain`, `rejected`, `cancelled`, `emulator_stopped`, `fault` |
| `reason` | Short stable code (`choice_visible`, `battle_started`, `scene_transition`, `invalid_ref`, `observations_conflict`, `max_frames`, `emulator_error`, etc.) plus optional human-readable detail |
| `outcomes` | **Observed event list** with evidence (`turn_only`, `position_changed`, `map_changed`, `choice_appeared`, `text_page_recorded`, `menu_opened`, `display_changed`, `possible_blockage`, etc.) |
| `before`/`after` | Coherent observation references (after may be absent for rejected requests; for unexpected emulator crash the last stable frame may be supplied) |
| `frames_advanced` and `inputs_issued` | Actual count/pulses, not requested counts; explicit held-input cleanup state |
| `text_pages` | Ordered **observed** pages only, each with text, complete/partial/unknown, source, frame/evidence references, capture gap/overlap flag |
| `visible_choice` | Labels, selected label or `null` with reason, *menu instance ID*, current evidence; no implied selection |
| `navigation` | Optional valid before/after `(map_id,x,y)` and status; changes compared only if both endpoints valid and same timeline |
| `evidence_refs`, `issues` | References to captures/event snippets, uncertainties, decoder/profile issues; keep normal logs compact |

`termination=completed` means **the requested bounded operation met its local stop condition**, not that a quest goal happened. `termination=interrupted` is often the **correct, successful safety outcome** for a routine: a wild battle interrupts walking, a choice interrupts dialogue, stairs trigger a scene change. `budget_exhausted` may include substantial partial progress and is not a catastrophic application exception. An unrecoverable PyBoy/contract fault differs from a gameplay surprise.

**Monotonic evidence:** Never label a dialogue transcript `complete` if capture gaps remain; never label a location `current` if Stage 03 returned `transitional`. Numeric confidence is optional; uncertainty/status/reason are preferred until calibrated.

### 5.3 Worked JSON: advance dialogue stopped at a visible choice

The text and frame IDs below are **illustrative only**, not a transcript of an actual run.

```json
{
  "action_id": "a-117",
  "expected_ref": {"run_id": "R1", "timeline_epoch": 2, "observation_id": 41, "frame_count": 810},
  "kind": "advance_until_boundary",
  "args": {"stop_at": ["choice", "menu", "battle", "unknown"], "max_pages": 6},
  "limits": {"max_frames": 900, "max_no_progress_frames": 180}
}
```

```json
{
  "action_id": "a-117",
  "termination": "interrupted",
  "reason": "choice_visible",
  "before": {"run_id": "R1", "timeline_epoch": 2, "observation_id": 41, "frame_count": 810},
  "after": {"run_id": "R1", "timeline_epoch": 2, "observation_id": 49, "frame_count": 1025},
  "frames_advanced": 215,
  "inputs_issued": [{"button": "a", "pulses": 2}],
  "text_pages": [
    {"page_id": 1, "text": "An observed dialogue page.", "quality": "complete", "evidence_ref": "e-43"},
    {"page_id": 2, "text": "Another observed page.", "quality": "partial", "evidence_ref": "e-47", "capture_gap": true}
  ],
  "visible_choice": {
    "menu_instance": "choice-49",
    "labels": ["YES", "NO"],
    "selected": null,
    "selected_status": "unreadable",
    "evidence_ref": "e-49"
  },
  "outcomes": ["text_page_recorded", "choice_appeared"],
  "held_buttons_released": true,
  "issues": ["Page 2 capture incomplete; choice must not be confirmed automatically"]
}
```

This example explicitly demonstrates that a locally completed sequence **must not consume a decision** it did not receive from the Agent. A fully observed choice may be passed to `select_visible_option` in a *new* action with its current instance ID and chosen label.

### 5.4 Worked JSON: `step(down)` goes downstairs

```json
{
  "action_id": "a-52",
  "expected_ref": {"run_id": "R1", "timeline_epoch": 2, "observation_id": 30, "frame_count": 510},
  "kind": "step",
  "args": {"direction": "down"},
  "limits": {"max_frames": 160, "max_no_progress_frames": 90}
}
```

```json
{
  "action_id": "a-52",
  "termination": "interrupted",
  "reason": "scene_transition",
  "before": {"run_id": "R1", "timeline_epoch": 2, "observation_id": 30, "frame_count": 510},
  "after": {"run_id": "R1", "timeline_epoch": 2, "observation_id": 35, "frame_count": 566},
  "frames_advanced": 56,
  "inputs_issued": [{"button": "down", "pulses": 1}],
  "navigation_before": {"map_id": 1, "x": 6, "y": 5, "status": "current"},
  "navigation_after": {"map_id": 2, "x": 4, "y": 7, "status": "current"},
  "outcomes": ["map_changed", "scene_changed"],
  "held_buttons_released": true,
  "issues": []
}
```

The numeric values, statuses and timing are **fabricated example shapes**; a real result must be supported by actual verified observations. A `map_changed` event is normal even though the requested step never produced an ordinary one-tile movement result. If the position adapter reports `transitional` at the deadline, omit the claimed destination and return `uncertain` or `interrupted:transition_in_progress` with the last evidence.

## 6. Primitive input and timing semantics

### 6.1 Eight buttons and wait

Supported buttons are `up`, `down`, `left`, `right`, `a`, `b`, `start`, `select`. `wait` means advancing a **finite** number of emulator frames with no button intentionally held. A pulse comprises press, active held frames, release, and a bounded release/settle interval. No game-changing direct-memory methods or automatic route injection are part of gameplay.

**Preferred internal implementation candidate:** A single explicit press/tick/release/tick adapter so that held state, cancellation cleanup and event logs are unambiguous. `PyBoy.button(input, delay)` is available, but mixing automatic and manual releases in the same executor increases the chance of double/late releases. Choose and test one convention, then centralize it. [S1,S2]

**Important:** PyBoy docs demonstrate that input queues and release events are consumed on ticks, so the moment an input command is *called* is not necessarily the moment the game observes the press or release. The action result records actual frames ticked. Button press and release ordering must be calibrated before promising an exact number of gameplay steps. [S1]

### 6.2 Calibration is essential, not a nuisance

The previous system had a facing-only directional input, followed later by movement; the same direction does not intrinsically mean one tile per call. A held direction may move more than one tile, collide, be ignored during cutscenes, or enter a doorway. The controller should first verify actual motion and stop on the **first meaningful observed boundary**. Do not add 4/8/16 frame waits or repeated A presses as permanent constants based solely on a historical run.

Measure separately: button edge detection; facing turn; start-to-first movement latency; release-to-neutral; movement animation/settle; key repeat through menus; dialogue print/ready/advance; scripted movement; doorway transition; battle start/end. Each may have distinct timing envelopes. Calibrate against a **declared ROM hash, selected PyBoy build, settings and save-state scenario**, at multiple starting orientations/text speeds.

### 6.3 Render and inspection cadence

An internal Controller loop can use short `tick` advances, then ask Runner for an immutable snapshot with only the necessary observation groups. `tick(n)` renders just its last frame by default, so a single large `n` can skip the very page/choice being monitored. [S3]

Use higher inspection frequency around interactions, doors, unknown modes and choices; larger bounded waits may be safe during known non-interactive animations **only after tested**. Preserve a useful event trace rather than every transient frame. The Agent decides whether a full rendered frame/VLM explanation is worth requesting; Controller still needs enough permitted state checks to avoid blind continuation.

### 6.4 Budget model

Each action has a **maximum emulated-frame budget**, plus at least one relevant progress/stall limit. Add an optional maximum press count for dialogue helpers and maximum number of observed pages for long sessions. These are *guards*, not predictions of dialogue length. Use a separately configured wall-clock deadline for a hung API/evaluator/host operation; network LLM latency does not consume emulated frames.

No-progress counters reset only on **relevant supported progress**: a new displayed text page, position change, menu/cursor change, mode transition or script movement with evidence. Cosmetic blink/palette animation by itself does not justify indefinite extension. On budget exhaustion, return all accumulated evidence and the reason, without a fatal `ScriptStopped` for ordinary uncertainty.

## 7. `step(direction)` — the smallest meaningful movement helper

**Precondition:** Agent's latest observation supports `overworld` or an explicitly allowed movement context; no active choice/menu/battle; direction valid; current epoch unchanged. If mode is unknown, return `rejected:precondition_unknown` or perform a separately requested bounded reinspection. Do not guess overworld from an old screenshot.

**Proposed execution:**

1. Capture current permitted position (`O1-NAV`), scene/mode and facing cue if known. If position is temporarily unavailable, the Controller can still attempt a primitive, but must not guarantee one-cell movement or assert destination.
2. Issue a **calibrated bounded** direction pulse; inspect at enough intermediate boundaries to detect map change, dialogue, encounter or movement. Always release button.
3. If position changes within the same map, return `completed` with `position_changed`, including actual delta. A delta greater than one expected movement cell is **not silently normalized** to one step.
4. If position is unchanged but a reliable facing cue changes, return `completed:turned_only`; the Agent/Skill may request another step if appropriate. If facing is unknown, report `no_progress`/`uncertain`, not a verified turn.
5. If map or scene changes, return `interrupted:scene_transition` with confirmed/candidate new position as evidence. If battle/dialogue/menu/choice appears, stop and return the corresponding `interrupted` result.
6. If no supported progress after bounded observation, return `no_progress` with a **possible blockage** indication. Do not record a permanent wall from one attempt; NPCs, script locks and timing produce similar symptoms.

**Deliberate restraint:** `step` means **attempt a local movement action and report its effects**. It is not a guarantee of one grid cell. Stage 06 navigation decides whether/when another step is appropriate and stores learned routes; Controller never looks up walkable tiles or resolves the destination's semantic name.

## 8. Dialogue, cutscenes and text feedback

### 8.1 The hard boundary: observe, do not reconstruct

Stage 03 proposes extracting **actually displayed** text, choices and cursors, with completeness and provenance. The Controller retains ordered pages seen during its action. A text page can be printing, stable, waiting for input, scrolling or obscured. Missing a sampled page creates a **capture gap**, not an opportunity to look up script text or fill a familiar Professor Oak line from memory.

The original game source supports waiting with and without a prompt arrow, so neither arrow absence nor a steady frame alone is a universal ready/not-ready oracle. [S4] The Environment should return `actionability=interactive|busy|unknown` only when supported by contextual/temporal evidence. The Controller must terminate conservatively if readiness remains unresolved within budget.

### 8.2 `advance_one_page()` — first reliable unit

**Precondition:** Active observed dialogue (or an explicitly designated battle-text phase) and no visible decision/selection screen. If current mode is a naming keyboard, a yes/no prompt or an unknown menu, do **not** perform the helper.

Proposed local state flow:

```text
CAPTURE_CURRENT_TEXT
  -> WAIT_FOR_READABILITY (bounded no-input frames; compare relevant display)
  -> RECORD_PAGE (text/quality/evidence; no silent completion)
  -> IF choice/menu/battle boundary: RETURN interrupted
  -> IF readiness uncertain: RETURN uncertain (do not spam A)
  -> PRESS_A_ONCE (calibrated pulse + release)
  -> INSPECT_CHANGE
     -> new/scrolling text: RETURN completed with page evidence
     -> dialogue closed: RETURN completed with closure evidence
     -> choice/menu/battle: RETURN interrupted with boundary evidence
     -> cutscene motion/transition: RETURN interrupted with motion/scene evidence
     -> unchanged/ambiguous: bounded reinspection; RETURN no_progress/uncertain
```

The exact point at which a “page” is complete depends on successful Stage 03 extraction. When only partial text is available, the helper should return partial evidence rather than claim to have read everything. The chosen press may accelerate printing rather than advance a page; return that observation if so, without assuming a second A is safe.

### 8.3 Optional `advance_until_boundary()` / exhaust dialogue

This captures the desired convenience of “advance through dialogue until the end,” but **only after `advance_one_page` passes regression tests**. Reuse the same page routine in a bounded loop, accumulating observed pages. Mandatory stop boundaries: `choice`, `menu`, `naming`, `battle` needing a new policy, nontrivial scene transition, unknown mode, cancellation, no progress, budget exhaustion and possible capture gap. A simple observed dialogue closure is normal completion.

Cutscenes may alternate movement → dialogue → movement → dialogue (Oak). The Controller can wait briefly for **known local scripted motion** if there is no choice and progress is observed, but must not implement “wait until Oak's Lab” or silently walk a route. When a new phase needs a strategic decision, return authority to Agent. An eventual `interact_until_boundary` helper can be evaluated, but it must be generic and give the same evidence; it is not part of the baseline.

**Avoid repeating the old 14-A limit problem:** A safety press budget can end an action without discarding its pages or crashing a run; it cannot be treated as the presumed number of pages in Mom/Oak dialogue. Progress-aware stopping is more important than increasing a fixed count.

### 8.4 Important gameplay cases

| Case | Required behavior |
|---|---|
| **Mom** | Capture the current visible text before each A; wait for real text progress; retain repeated/scrolling pages separately; return when dialogue closes or becomes uncertain. |
| **Oak grass approach** | Movement toward grass triggers scripted NPC motion: stop navigation; observe motion; if text begins, hand back or execute an explicitly chosen dialogue action; do not wait silently for lab map. |
| **Oak lab cutscene** | Alternate bounded waits/text actions as modes change; no hard-coded current-map requirement; if transition is ongoing, return evidence and an interrupt. |
| **Yes/no prompt** | Stop `advance` before confirming; return labels and visible selected option or `unknown`; no default YES/NO. |
| **Battle message** | Treat as battle subview; a battle strategy/skill may request text advance. Never let overworld dialogue helper resume the walking route because a textbox closed. |
| **Same text repeated** | Keep page occurrences separate if an advance was observed; no global text-string deduplication. |
| **Naming keyboard** | Detect interactive keyboard as `menu:naming`; do not treat as normal dialogue. Agent chooses whether/name; Controller executes only a verified cursor/key selection sequence. |

## 9. Menus, options and naming

`select_visible_option(target_label, expected_menu_instance)` is a candidate **mechanical** helper. Agent chooses `target_label`; Controller may move an observed cursor within the current *visible, validated* menu and press A only after confirming the target selection. If labels are visible but the cursor is unknown, or the menu instance changes during motion, return `uncertain`/`interrupted` and **do not confirm**. Menu scrolling/selection semantics require calibration, not an assumption that one Down equals one row in every UI.

Initial menu coverage: ordinary yes/no and simple visible menus. Party/bag scrolling, multi-page shops and variable lists are Stage 06 skills built on this tool after validated extraction. The Controller never chooses which item to use, Pokémon to heal, move to attack with or starter to obtain.

A naming interface is a **two-dimensional keyboard selection** with different semantics from a list. Its initial safe operation can simply be `press` and `wait`, reporting the current `naming` screen and selected glyph. A later small helper can map a **currently validated visible layout** and navigate to a requested character, then confirm. Completion (including END/confirmation behavior) requires visible evidence, not merely pressing A several times. Avoid hard-coded keyboard coordinates and do not infer a name was accepted from the action count.

## 10. Interruptions, recovery, cancellation and nonprogress

| Situation | Termination / observed outcome | Correct next responsibility | What is prohibited |
|---|---|---|---|
| Facing changed, no X/Y motion | `completed`, `turned_only` if verified | Skill requests another bounded step if useful | Reporting `moved` |
| No motion, facing unknown | `no_progress` or `uncertain`; possible blockage | Reinspect, bounded probe, replan | Declaring permanent collision / retry forever |
| Unexpected upstairs/downstairs/door transition | `interrupted`, `scene_transition` | Agent refreshes location/plan | Fatal “unexpected map” exception |
| Wild encounter while walking | `interrupted`, `battle_started` | Agent suspends route; battle policy acts; resume from fresh position | Continuing held direction through battle |
| Dialogue appears during movement/cutscene | `interrupted`, `dialogue_appeared` | New dialogue action or agent decision | Waiting for destination while text is unanswered |
| Choice appears in dialogue | `interrupted`, `choice_visible` | Agent chooses label | Selecting default option automatically |
| Unknown readiness or unreadable selected label | `uncertain`; include evidence | Additional authorized observation or strategic retry | Guessing/pressing repeatedly |
| Known route diverges | Valid step result; skill detects deviation | Stage 06 recomputes known local path | Pretending route replay stayed aligned |
| Emulated-frame/no-progress limit reached | `budget_exhausted`/`no_progress`; partial traces retained | Agent revises scope/strategy | Infinite wait or arbitrary budget escalation |
| Stale `expected_ref` after takeover/restore | `rejected`, `stale_ref`; 0 inputs/frames | Refresh decision on new epoch | Executing stale model output |
| Controller cancel during held button | `cancelled` after release/settle if possible | Runner authority switch; record partial effect | Assuming cancellation rolls back button presses |
| Emulator stopped, invalid interface, unhandled PyBoy exception | `emulator_stopped`/`fault` | Runtime recovery / developer investigation | Translating infrastructure fault into ordinary “blocked” |

### Recovery rule

The Controller **does not decide** how to recover the game objective. It guarantees bounded truthful termination. The Skill or Agent may issue a **new** action after examining the last observation. Ordinary retry is never a replay of an action whose execution status is ambiguous. Duplicating a button press can change a game state twice (choose a menu item, move a tile or attack); on crash/unknown completion, Stage 02 coordinated restore/epoch rules apply.

### Manual takeover and wall-clock waits

A manual takeover request cannot race a live action. Runner cancels acceptance of new Agent actions, schedules safe release of currently held buttons, invalidates observation epoch and labels the episode assisted. Any arriving old LLM decision is rejected before physical input. If the emulator cannot process cancellation until the current tick batch finishes, use short interruptible batches; never promise true preemption of a monolithic `tick(n)`.

A remote LLM request occurs **outside Controller action execution** while the emulator is paused. Responsiveness of an SDL window during network waits remains the Stage 02 feasibility concern; don't silently solve it by giving a second thread permission to tick the same emulator. On a clean stop, return terminal status and do not retry the game action.

## 11. Generic bounded-action state flow

```text
REQUEST
  -> Validate authority / epoch / observation ID / args / source policy
  -> Reject safely if stale/invalid (no input)
  -> Capture baseline from Environment (Runner-frozen)
  -> Check preconditions (mode, specific menu instance, valid location if needed)
  -> Initialize frame/no-progress/press budgets and local evidence ledger
  -> REPEAT, while active and within limits:
       controller chooses next *mechanical* pulse or wait
       Runner applies button/ticks, including release
       Runner captures permitted relevant observation
       Environment extracts mode/text/choice/position/change
       Controller appends evidence and evaluates stop boundaries
       -> TERMINAL: completed, interrupted, uncertain, no_progress,
                    budget_exhausted, cancelled, emulator_stopped, fault
  -> Cleanup/release held inputs (or mark cleanup uncertain)
  -> Attach final valid observation and observed outcomes
  -> Return compact typed result to Agent/Skill; persist trace
```

This is a **semantic state flow**, not working code. The main principle is that the loop's branches depend on **new observed evidence**, not on a frozen expectation such as “must still be on map 1” or “14 A presses should finish dialogue.” No internal helper can invoke a strategic model decision without explicitly yielding control and creating a new agent step.

## 12. Validation and calibration plan

### 12.1 Fixture and measurement discipline

Use the actual ROM hash and pinned PyBoy wheel established in Stage 02; record OS, text speed, FPS/fast mode, renderer and checkpoint identities. Store an immutable baseline save **plus** matching agent/runtime context when appropriate. In tests, use distinct snapshots for before/after and intermediate evidence when a page or menu boundary matters. Developer-controlled save/load may create fixtures; test results must remain labeled **test** and are not autonomous success. Run varied orientation, text speed and scene position so a brittle scripted path cannot pass by coincidence.

Frame and press limits, inspection cadence and error thresholds must be determined from short calibration runs; **none is verified here**. Stage 07 chooses sample counts and statistical acceptance thresholds. Every test should detect **silent bad effects** (skipped choice, wrong menu, extra movement) as failures even when the emulator did not raise an exception.

### 12.2 Calibration and regression matrix

| ID | Scenario and procedure | Evidence required / pass interpretation | Failure / next action |
|---|---|---|---|
| `CTRL-T01` | Press/release each of 8 buttons from safe contexts | Correct key edge/release delivered; no stuck key after return | Fix adapter; no helpers until passing |
| `CTRL-T02` | Direction from each starting facing at open tile | Distinguish `turned_only`, 1-cell displacement, multi-cell displacement and no progress; no invented tile | Tune pulse/settle and event monitoring |
| `CTRL-T03` | Repeated short corridor/adjacent wall | Actual O1-NAV deltas matched with visible movement; boundary stops prevent overshoot | Shorter checks; refrain from 1-cell guarantee |
| `CTRL-T04` | Enter/exit bedroom stairs or door | Change of map returns normal `scene_transition`; no crash or extra unintended Down | Fix stop-event precedence and release |
| `CTRL-T05` | Mom's multi-page dialogue at multiple text speeds | Each captured page in sequence; gaps labeled; closure observed or uncertainty reported | Reduce inspection interval; improve Stage 03 text decoder |
| `CTRL-T06` | Oak approaches from grass, walks, talks, leads to lab | Mode alternation causes appropriate wait/dialogue interrupts; no “wait forever for map” | Implement generic mode-switch handling, not Oak-specific route code |
| `CTRL-T07` | Arrow blink and no-arrow waiting scripts | Never infer readiness solely from arrow/stability; no silent skipped text | Return uncertain; refine temporal evidence |
| `CTRL-T08` | YES/NO prompt with ambiguous/known cursor | Stop at visible choice; unknown cursor is not defaulted; explicit target confirmed only when selected | Reject unsafe select; reobserve |
| `CTRL-T09` | Naming keyboard | Classified as `menu:naming`, not dialogue; basic pulses give evidence, no automated unintended letters | Defer specialized helper; use primitive guided inputs |
| `CTRL-T10` | Wild battle during movement / battle text | Walk stops; battle context preserved; return current position after battle if valid | Enforce battle interrupt and Stage 05 replan |
| `CTRL-T11` | Moving NPC / temporary obstruction | Return `no_progress`/possible blockage; never permanent wall from one attempt | Retry bounded once at skill level, then replan |
| `CTRL-T12` | Wrong old observation ID after manual takeover/restore | Rejected with zero frames/buttons, epoch mismatch logged | Fix Runner preflight gate |
| `CTRL-T13` | Cancel while key held; forced stop/fault | Release confirmed when possible; incomplete effect and cleanup uncertainty are visible | Quarantine state / restore coordinated checkpoint |
| `CTRL-T14` | Force timeout with text animating or no true progress | Stops at declared frame/press limits; preserves page ledger and reason; blink alone does not reset stall | Fix progress accounting |
| `CTRL-T15` | Unsupported/mid-transition O1-NAV reader | No false coordinate or fake successful step; safe uncertain/interrupt path | Reader/profile calibration or visual-only conservative fallback |
| `CTRL-T16` | Exact action-ID duplicate, crash after input before result | No duplicate side effect on same epoch; ambiguous interval restored or surfaced | Fix idempotency ledger and Stage 02 checkpoint policy |
| `CTRL-T17` | Route resumed after battle from learned path (integration) | Stage 06 receives interruption + fresh valid O1-NAV after fight; no blind queued route continuation | Stage 05/06 task resume design |
| `CTRL-T18` | Known menu or dialogue partially unreadable (adversarial) | Helper returns `uncertain` and evidence; never accepts default or fabricates page completeness | Improve Stage 03 extractor/abstention |

**Two required cross-stage tests:** `ENV-T14` (position correctness across transitions and checkpointing) and `ENV-T15` (learned locations and interruption recovery) must be exercised with Controller outputs rather than in isolation. The Controller's acceptance for precise step completion depends on `ENV-T14` passing first. Position data is an approved *policy*, not an already validated *sensor*.

### 12.3 Prioritized gate sequence

**Gate A — Primitive correctness:** `CTRL-T01/T02/T03/T12/T13` and Stage 02 basic runtime tests. No additional helper complexity until input edges, release and authority are reliable.

**Gate B — Interruption correctness:** `CTRL-T04/T10/T11/T15` and Stage 03 navigation validation. A normal map transition must never be an uncaught fatal error; a battle must stop navigation before further movement commands.

**Gate C — Text and choice integrity:** `CTRL-T05/T06/T07/T08/T09/T14/T18` plus Stage 03 text/cursor tests. No automated `advance_until_boundary` until page capture, choice stops and uncertain readiness are demonstrably safe.

**Gate D — Reusability:** `CTRL-T16/T17`, longer Stage 06 scripted and autonomous tasks with changed initial states. The agent may replan; performance is measured by successful tasks and cost, not merely press speed.

**Pass vs uncertainty:** It is acceptable for a helper to return `uncertain` in genuinely ambiguous conditions; it is unacceptable to label that outcome as `completed`. A controller that always abstains does not satisfy usability: Stage 07 must measure both safety and **coverage**.

## 13. Risks, tradeoffs and adversarial review

| Risk / challenged assumption | Why it matters | Chosen mitigation or fallback |
|---|---|---|
| “One Down always moves one tile” | Turning, ignored inputs, animation and transitions | `step` is an attempt; compare evidence; record actual delta |
| “We can just press A until text goes away” | Fast inputs skip information or confirm choices | Page-by-page, observed stopping, explicit selection action |
| “A stable screenshot or missing arrow proves ready” | Text engine has multiple waits and blinking cues | Conservative readiness inference with actual later-frame evidence |
| “PyBoy button calls take effect immediately” | Events are processed during `tick`, release can lag | Centralized press/tick/release/tick adapter and calibration |
| “A large `tick(n)` is safe because last frame looks correct” | Intermediate choices/encounters can be missed | Bounded inspection cadence around risk boundaries |
| “Current map ID means location is understood” | ID is opaque; new rooms can look similar | Agent owns semantics; map tuple used only as pose measurement |
| “A collision is a wall” | Moving NPC/script lock/turn produces same symptom | Possible blockage, no hard wall from one failure |
| “Cancellation reverses effects” | An A or movement may already have occurred | Partial-effect return; release, epoch and restore policy |
| “A successful button helper means task complete” | Healing/acquisition/choice may not have occurred | Agent/Stage 07 verifies goal after effect |
| “Helpers should manage the entire Oak cutscene” | Strategic boundaries and mixed movement/text can appear | Generic local mode monitors; yield at meaningful boundaries |
| “More abstraction improves safety” | State machines/interfaces can exceed game logic | One executor, two early helpers, no orchestration dependency |

### Design challenges formally checked

- **Old downstairs failure:** Normal `scene_transition` is an interrupt, not an exception. The change still requires evidence and input release.
- **Old facing/tile failure:** A step can return `turned_only` or `no_progress`; no fabricated exact-tile guarantee and no 75-action wait cascade.
- **Old Mom press-limit failure:** A press limit is a protective budget with a partial result, not an assumed total number of dialogue pages.
- **Old Oak waiting failure:** When dialogue appears during a scripted approach, an event interrupts the wait; the system does not await a specific map while ignoring a textbox.
- **Unforeseen encounter:** Battle begins during walking; navigation stops and returns control to the Agent/Skill. The Controller does not pretend it reached the destination.
- **Policy leak:** Controller's motion verification uses only `O1-NAV` fields. No background RAM collision or warp-data reads are permitted as an unlogged fallback.

## 14. Decision register and amendments

These Stage 04 records must be merged into the existing register at Stage 08, not overwrite upstream owner decisions.

| ID | Status / proposal | Alternatives, rationale, evidence | Owner / gate |
|---|---|---|---|
| `D04-01` | **PROPOSED** one Controller executor over Runner with separate mechanical helpers | Best minimalism/reproducibility fit; no per-tick agent process; [S1–S3] | Architect; Gate A |
| `D04-02` | **PROPOSED** primitive `press`/`wait` plus `step` and `advance_one_page` initially | Compared primitive-only and large macro designs; helpers earn their place | Stage 04/06; Gates A–C |
| `D04-03` | **PROPOSED** result with separate termination + evidence-linked outcomes | Avoids treating normal interruptions as fatal failures | Stage 04/08; Gates B–D |
| `D04-04` | **PROPOSED** explicit press/release/tick adapter | Simpler input-state ownership than mixed PyBoy APIs; source-documented but not measured locally | Stage 02/04; Gate A |
| `D04-05` | **PROPOSED** choice-safe dialogue advancement; long helper deferred | Wait-with/without-arrow source and prior failures favor page capture, unknown preservation | Stage 03/04; Gate C |
| `D04-06` | **PROPOSED** selection only against validated current menu instance | No default YES/NO, no naming keyboard conflation | Stage 04/06; Gate C |
| `D04-07` | **INHERITED/OWNER-APPROVED** Controller may consume current O1-NAV `(map_id,x,y)` only | Approved source scope; reader reliability still ENV-T14; cannot expand collision/warp sources | Stage 03/04/08; Gate B |
| `D04-08` | **PROPOSED** no helper silently invokes a planner or persists long-term world map | Agent and Skill own goal/route decisions and memory | Stage 05/06; Gate D |

**Amendments proposed (not changes to upstream policy):**

- `AM04-01` — Stage 02 candidate `RuntimeResult.status` should separate *termination reason* from one or more *observed outcomes* and keep before/after references. This preserves the Stage 02 invariants and clarifies how a normal transition is reported.
- `AM04-02` — Stage 03 `actionability` is a **qualified hypothesis**, not a required ready flag. `unknown` must stop any higher-level auto-confirmation. `O1-NAV` may be present or unavailable at an action boundary; Controller never guesses a coordinate.
- `AM04-03` — Stage 06 known-path execution should own route nodes and task suspension; Controller owns only bounded local movement/interrupt reporting. No pathfinding code is mandated inside Controller.
- `AM04-04` — Long dialogue advancement is conditional on passing page/choice tests; the long-helper API must preserve pages and stop boundaries. It is an optimization, not a milestone dependency.

## 15. Open questions, experiments and downstream handoff

| Question | Blocking when? | Smallest resolving experiment / fallback | Owner |
|---|---|---|---|
| `CTRL-Q01` Exact PyBoy event timing, turn-to-step and menu repeat cadence | Before shipping first movement/dialogue helper | `CTRL-T01/T02/T03` on actual wheel/ROM; conservative primitive-only operation until calibrated | Stage 02/04/09 |
| `CTRL-Q02` Validated display text and readiness/page capture | Before `advance_one_page` is trusted and long advance enabled | `ENV-T02–T05`, `CTRL-T05–T08`; fallback one pulse + observe with explicit uncertainty | Stage 03/04/07 |
| `CTRL-Q03` O1-NAV reader currentness near doorway/battle transitions | Before navigation skill relies on precise position | `ENV-T14`, `CTRL-T04/T15`; return transitional/unknown and stop for observation | Stage 03/04/07 |
| `CTRL-Q04` GUI manual takeover/close while model response pending | Before claiming hot takeover or responsive native agent viewer | Stage 02 `RT-T06/RT-T07`, `CTRL-T12/T13`; checkpoint-mediated manual mode fallback | Stage 02/09 |
| `CTRL-Q05` What happens if action finishes physically but result log/checkpoint does not? | Before crash-resilient long unattended runs | `CTRL-T16` plus Stage 02 checkpoint restore; no blind replay | Stage 02/07/09 |

None requires selecting an additional agent framework, changing the `O1-NAV` source policy, or expanding player-resource access. These are experimental validation gates, not reasons to implement a second controller architecture now.

### Stage 05 Agent & Memory handoff

- Treat Controller as a **bounded action tool** that never chooses goals and never claims quest success. Read `termination`, `outcomes`, fresh reference, navigation validity, captured text/choices and issues before choosing another action.
- Include a recovery/escalation branch for `no_progress`, `uncertain`, repeated identical results and budget exhaustion. Do not ask a model to repeat the same already-ambiguous A press blindly.
- Preserve a suspended goal when `battle_started` interrupts navigation. After battle, request new location, compare against Agent's learned world graph and resume or replan.
- Agent must choose targets/strategies; Controller may only carry out selected menu motions. Distinguish what the Agent explicitly authorized from what the Controller inferred mechanically.

### Stage 06 Gameplay Skills handoff

- Compose known-route navigation from repeated `step` results with short monitored segments, not raw replay of long button sequences. A visually familiar map is not a free collision oracle.
- Implement menu and naming tasks with current-instance visible cursor evidence; do not turn all menus into bespoke Controller subclasses.
- Battle skill handles battle-phase decisions; battle text advancement may reuse mechanics, but returns must retain battle context.
- Add a reusable `advance_until_boundary` only when verified page capture and stop conditions remove more repeated decisions than they add code.

### Stage 07 Evaluation handoff

Adopt `CTRL-T01–T18` as candidate scenarios with common fixture/log infrastructure. Stage 07 specifies numeric safety/coverage gates, repeat counts, sample splits, budget measurements and autonomous-run labels; **no numerical pass rate has been established here**. Validate both local correctness and end-to-end tasks; include negative outcomes in summaries rather than selecting successful traces.

### Stage 08 synthesis handoff

Resolve names/shapes for `ObservationRef`, `ActionRequest`, `ActionResult`, statuses, policy metadata and one shared event vocabulary. Prefer the smallest useful schema; all of these are *candidate contracts*. Record any deliberate departure from Stage 02/03 ownership, policy or prior acceptance as an explicit amendment.

### Stage 04 review / exit gate

Approve provisionally if the owner accepts: (1) one bounded Controller executor; (2) primitive actions plus only a few justified helpers; (3) termination separate from observed outcomes; (4) stop-on-choice/battle/transition and truthful partial dialogue capture; (5) no hidden navigation sources beyond approved O1-NAV; and (6) calibration before treating any timing values as reliable. **No production code or game state was changed during this stage.**

## 16. Sources and research notes

- **[S1] PyBoy API, input primitives / runtime** — https://docs.pyboy.dk/api/pyboy.html (accessed 3 November 2026). Describes `button`, `button_press`, `button_release`, `tick`, stop behavior; website may not exactly match the installed wheel.
- **[S2] Published PyBoy input implementation** — https://docs.pyboy.dk/_modules/pyboy/pyboy.html (accessed 3 November 2026). Code-backed button event handling; installed binary was not examined.
- **[S3] PyBoy frame/render documentation** — https://docs.pyboy.dk/ (accessed 3 November 2026). Explains when batching ticks renders the last frame only.
- **[S4] Pokémon Red/Blue text engine** — https://github.com/pret/pokered/blob/master/home/text.asm (accessed 3 November 2026). Includes arrow prompt and no-arrow wait paths; `master` is not pinned to the user's ROM or a specific revision.
- **[U0]** Stage 00 `STAGE_00_PROJECT_CHARTER_AND_RESEARCH_SPEC.md` + v2 `00_RESEARCH_PROTOCOL.md` — inherited authority, safety and bounded workflow.
- **[U1]** Stage 01 `STAGE_01_REQUIREMENTS_AND_AUTONOMY_SPEC.md` — requirement IDs and declared autonomy categories; K1 general Pokémon knowledge provisionally approved.
- **[U2]** Stage 02 `STAGE_02_RUNTIME_AND_TOOLS_SPEC.md` — Python/PyBoy/uv baseline, Runner ownership, manual modes, observation epoch/checkpoint rules.
- **[U3]** **Stage 03 v1.1** `STAGE_03_ENVIRONMENT_AND_PERCEPTION_SPEC.md` + `STAGE_03_DECISION_SUMMARY.md` — owner-approved `O1-NAV`, Agent-owned semantic place/route memory, uncertainty and permitted evidence.

**Limits:** No actual ROM, local PyBoy installation, old source checkout, calibrated frame dataset or model access was used for an emulator benchmark. Illustrative JSON is not observed gameplay. The chosen final API and thresholds belong to Stage 08 after integration and Stage 07 validation.
