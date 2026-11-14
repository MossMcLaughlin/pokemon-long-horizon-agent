# Pokémon Blue Agent — Stage 01: Problem, Requirements, and Autonomy Specification

**Version:** 0.1 (owner review draft)  
**Date:** 2026-11-03  
**Status:** Proposed, not yet incorporated into the frozen master technical specification  
**Upstream authority:** Approved Stage 00 charter; v2 `00_PROJECT_OVERVIEW.md`, `00_RESEARCH_PROTOCOL.md`, and `01_PROBLEM_AND_REQUIREMENTS.prompt.md`  
**Downstream consumers:** Stages 02–07; Stage 08 integrates final decisions  
**Purpose:** Define *what* constitutes a functioning autonomous Pokémon Blue agent and how to verify it. This is a requirements specification, not an emulator/API, model, or algorithm selection.

## 1. Executive decisions and boundaries

| Decision | Recommendation | Status / owner | Reason |
|---|---|---|---|
| RQ-D01 | Distinguish **goal-directed autonomy** from fixed scripts, human-directed controller testing, and external guided execution. | **Proposed / Stage 01** | Milestone completion without autonomous decisions is not evidence of an agent. |
| RQ-D02 | Treat **starter acquired**, **Boulder Badge verified**, and **Champion defeated** as increasingly broad outcome milestones; test autonomy separately from outcome. | **Proposed / owner review** | Avoid a successful route recording being mistaken for a generalizable policy. |
| RQ-D03 | Use a **playable-new-game** starting state for first evaluation; separately label any title/intro handling. | **Proposed** | Initial character/menu setup should not obscure the core navigation/agent evaluation; PyBoy can also provide setup helpers. |
| RQ-D04 | Allow **general Pokémon knowledge and memory acquired during play**; prohibit a fixed action walkthrough as the agent's main policy. | **Proposed / owner review** | Keeps planning meaningful while not requiring the agent to rediscover basic Pokémon mechanics. |
| RQ-D05 | Keep screenshot-only vs read-only/hybrid observation **open**, with a recommendation to evaluate restricted hybrid state as a pragmatic baseline. | **Material policy decision / owner before Stage 08** | Reading state is not cheating if disclosed and read-only, but changes what the portfolio demonstrates. |
| RQ-D06 | Permit fixture checkpointing, game-state mutation, and human commands **only in explicit research/test modes**; prohibit these in evaluated gameplay progression. | **Inherited, mandatory** | Reproducibility without hidden assistance. |
| RQ-D07 | Use an **observable action-feedback loop**, finite action budgets, progress detection, and explicit interruption statuses. | **Inherited, mandatory** | Addresses historical movement/dialogue failures without endless extra presses. |
| RQ-D08 | Require **repeatable scenarios with changed starting conditions** before making broad autonomy claims. | **Proposed** | One path from one orientation may overfit. |
| RQ-D09 | Treat **full game** as a target, not a demand to implement all capabilities before first useful milestone. | **Inherited / proposed staging** | Maintains small codebase and short feedback cycles. |

**Not decided here:** PyBoy version, whether RAM map IDs/coordinates are permitted, exact observation shape, joystick/frame timings, model/provider, dialogue algorithm, route planner, repository layout, and pass-rate thresholds. These require Stage 02–07 evidence or owner policy approval.

## 2. Problem definition

### 2.1 Product goal

Build a maintainable, Python-first agent that plays **the original Pokémon Blue** through normal Game Boy inputs. The agent must observe the game, maintain relevant knowledge, choose goals and actions, react to their actual outcomes, and recover when execution deviates from expectation. It must eventually reach the Champion victory, with defeating Brock as the first substantial goal.

The system is successful not because it presses a predetermined list of buttons, but because it can **close the observe → decide → act → verify → update loop** across novel or varying situations while using inexpensive, deterministic routines for well-understood mechanics.

### 2.2 What the product is not

- **Not a route macro:** An exact startup input script can be a control fixture or baseline, not the autonomous policy.
- **Not an always-on vision benchmark by default:** Requiring screenshots alone is an optional research/evaluation track, not a precondition for a useful agent.
- **Not a game cheat:** No warp, direct party editing, badge/event flag setting, HP edits, or encounter injection during an evaluated run.
- **Not necessarily a multi-agent system:** Multiple model workers or frameworks require demonstrated benefit; the behavioral requirement is one coherent decision authority.
- **Not a fully generalized Game Boy player:** This is a Pokémon Blue system with reusable internal mechanics, not a commitment to support other ROMs.
- **Not a speedrun:** Wall-clock speed and model cost matter, but legitimate successful progression and correct feedback take priority over minimizing frames.

### 2.3 Why this problem is hard

The agent receives incomplete and sometimes ambiguous information; the game changes modes (overworld, dialogue, cutscene, menu, battle); button effects are context- and timing-dependent; long sequences have interruptions; goals require resources and prior events; and knowledge must remain consistent when a run resets or resumes. The previous starter script reportedly failed around stairs/transitions, turning without movement, Mom's dialogue, and Oak's alternating movement/dialogue. These are **historical regression scenarios**, not a verified diagnosis of root causes.

## 3. Operational definition of autonomy

### 3.1 Core criterion

An evaluation episode is **autonomous under its declared policy** when:

1. The owner supplies an objective, a declared starting state, allowed background knowledge, and run limits **before** the episode.
2. After starting, gameplay actions are selected by the agent/policies it has invoked, using permitted observations and its recorded memory; no human selects intermediate actions or tactical goals.
3. All gameplay progression occurs through ordinary controller inputs; the evaluator may independently verify results using privileged data, but that data is not covertly exposed to the agent.
4. The system reports action outcomes, unexpected events, progress, failures, and recovery. An inability to continue is an honest failure, not silently repaired by human input.
5. Evidence includes observation and action provenance, agent/policy decisions, final state, and any reset/intervention/knowledge retrieval.

An agent can delegate a *known local routine* to deterministic code without losing autonomy, provided the agent chose the objective, the routine is interruptible, and unexpected observations can return control for revision. Conversely, having an LLM choose the first step does not make a 100-button predetermined route autonomous.

### 3.2 Declared episode categories

| Label | Human / fixture role | What the result can support |
|---|---|---|
| **AUTONOMOUS–NEW** | One approved new/playable game start; no gameplay intervention; predeclared knowledge policy | Primary autonomous milestone claim from a fresh starting state |
| **AUTONOMOUS–CHECKPOINT** | Start from an immutable, predeclared saved state; no subsequent intervention | Local capability or recovery autonomy, **not** a full uninterrupted game completion claim |
| **SCRIPTED / REGRESSION** | Fixed button path, human-selected next actions, or replay of a prior exact sequence | Controller reliability only, not planning autonomy |
| **MANUAL / ASSISTED** | Human takes over or tells agent a tactical answer mid-run | Debug or assisted result; never counted as uninterrupted autonomous success |
| **INSTRUMENTED–FIXTURE** | Setup may edit emulator party, badges, battles or location | Isolated subsystem tests only; cannot be scored as legitimate game progression |
| **GUIDED–EXTERNAL** | Location-specific guide or externally provided route may be consulted during play, if explicitly authorized | Agent can execute/analyze aided plans; cannot claim independent exploration |

All categories must separately declare the **observation tier** and **prior-knowledge tier** defined below. E.g., `AUTONOMOUS–NEW / O1 / K1` is a valid precise label; `autonomous` alone is incomplete.

### 3.3 Starts, stops, resets, and human interventions

- **Episode start:** Unique run ID, ROM identification/version or hash, PyBoy version, checkpoint ID or fresh start mode, goal, allowed observation and knowledge tiers, model/provider versions, selected settings and run limits are recorded.
- **Playable-new-game:** The first ordinarily controllable initial game state after initial player naming/configuration. Using a PyBoy helper to skip the title/intro is acceptable *only when this setup mode is labeled*. It is not evidence that the agent handled title-screen character creation.
- **Starter evaluation:** Begin before Oak's interception/starter event, not from a checkpoint where one is already chosen; select a starter based on observations/goal and confirm its acquisition. Rival battle can be its own subsequent test.
- **Brock evaluation:** Begin from a declared earlier point, ideally the playable new game for the end-to-end claim; record any separate checkpoint-based capability tests as such.
- **Champion evaluation:** From the declared start to confirmed Champion victory with one continuous causal timeline. A crash/restart may be allowed **only if** restored from a coherent emulator+agent checkpoint with no manual/game-state changes; such a restored episode must be labeled `resumed`, not claimed to be uninterrupted wall-clock execution.
- **Human rescue:** Any human gameplay button, location hint that changes the tactical plan, manual state correction, or undeclared guide lookup marks the episode assisted from that point. Research may continue, but autonomous scoring stops or restarts from a predeclared state.
- **Reset policy:** Resets for development are normal, but count as separate attempts. Do not discard failed attempts from reported denominators. Restoring an earlier checkpoint **to retry a failed battle/choice** is a new attempt, unless an evaluation protocol explicitly defines permissible retries. The definition must be fixed before running.
- **Timeout/abort:** An honest terminal reason, last observation, attempted action, and recovery context are retained. A successful button call is not automatically successful navigation/dialogue/battle.

### 3.4 Autonomy robustness versus lucky runs

Minimum demonstrations must test meaningful differences, not just replay the same save with the same timing: alternate initial facing or positions where legal, text speed or transition timing, different starter choices when within policy, an obstructed path, and routine random encounters. Some differences can be isolated in checkpoint tests; not every variation must appear in every full episode. Stage 07 sets sample size and quantitative pass gates.

Do not demand that the agent solve events outside normal gameplay or novel ROM hacks. A correct response to uncertainty can be to inspect, wait safely, replan, or stop with evidence.

## 4. Game tasks and capability inventory

### 4.1 First milestone: obtain starter

**Representative original-game progression** (illustrative, *not* a route to embed as policy): initial bedroom/house → Pallet outside → north toward Route 1 where Oak intercepts → Oak leads the player to the lab → the agent interprets conversation, selects a Poké Ball/starter, handles a confirmation or naming choice, and verifies a Pokémon is now in the party. The source game contains a scripted Oak walk-to-lab sequence; it can interleave input-disabled movement and dialogue. Sources: original-game disassembly and known walkthrough outline [S2, S3].

Minimum capabilities: detect mode changes; move and turn; find/interact with relevant objects; deal with dialogue pagination and a visible choice; wait during cutscenes; verify a progress condition; and reconsider a failed or interrupted action. No independent route planner, battle policy, inventory browser, OCR model or full map database is required **unless chosen perception strategy demonstrably needs one**.

### 4.2 Brock milestone: first badge

A representative baseline includes starter/rival battle, Route 1 travel to Viridian, Oak's Parcel and return, travel through Route 2/Viridian Forest to Pewter, and battle Brock. This is the intended domain scope, not a preloaded instruction list. The Viridian Mart parcel and the path through Viridian Forest are described in Red/Blue game guides; the Oak/Viridian event logic also appears in the original-game source [S3–S5].

For robust autonomous progress the agent must handle wild and trainer battles; decisions about battles/HP/PP; repeated travel and map transitions; interaction with NPCs and dialogue; route blockage or unexpected battle; and evidence of the Boulder Badge. Healing and simple party/resource checks are necessary as *capabilities to evaluate*, even if a single successful Squirtle run can avoid explicit shopping, capture, or recovery. **Do not make catching Pokémon, shopping, or a specific starter mandatory for Brock** unless test evidence proves they are required by the agreed demonstration conditions.

### 4.3 Longer-term Champion milestone

Full-game play additionally requires multi-goal progression, many route/dungeon and city revisits, menu/item and party management, managing teams over many battles, acquiring and applying field moves, entering context-sensitive locations and handling puzzles/branching paths. In standard Red/Blue progression, Surf and Strength are required later; Victory Road includes Strength boulder-switch puzzles. Flash and Fly are useful but are not generally mandatory for winning. Sources [S4, S6]. This implies reusable **field-move interaction, puzzle-state verification, and persistent world/task memory** must eventually be supported, but not implemented before the early vertical slices work.

### 4.4 Capability priority matrix

`MUST–Starter` means core first playable milestone; `MUST–Brock` means needed for reliable first-gym autonomy; `LATER–Champion` means required/likely for complete-game target. Optional items are not silently promoted into Stage 01.

| Capability | Starter | Brock | Champion | Notes |
|---|---|---|---|---|
| Ordinary eight-button inputs, settling, mode recognition | **MUST** | **MUST** | **MUST** | Minimal mechanical foundation |
| Interruptible dialogue, pages, visible choices | **MUST** | **MUST** | **MUST** | No blind unlimited A-press loops |
| Scene/cutscene/door transition handling | **MUST** | **MUST** | **MUST** | Interrupted movement is a normal result |
| Basic local movement and interaction | **MUST** | **MUST** | **MUST** | Facing-only step is valid outcome |
| Goal choice, state-based replanning, progress tracking | **MUST** | **MUST** | **MUST** | Defines agent behavior |
| Basic party verification (starter acquired) | **MUST** | **MUST** | **MUST** | Could be a visible party/menu check or approved read-only mirror |
| Battle actions and response to HP/PP/turn outcomes | After starter | **MUST** | **MUST** | Opening rival battle is a useful early check |
| Multi-map navigation, landmark/route memory | Minimal | **MUST** | **MUST** | Avoid needing complete Kanto map before Brock |
| Resource awareness and healing | Not required | **MUST** capability | **MUST** | Necessary for robust play, not necessarily used every run |
| Item browsing and consumption | Not required | **SHOULD** | **MUST** | Recovery and longer-term progression |
| Pokémon catching and party switching | Not required | **SHOULD** | **MUST** capability | Some policies may finish Brock without either |
| Shopping/resource acquisition | Not required | **SHOULD** | **MUST** capability | Avoid overfitting to infinite free healing/items |
| Task suspension/resumption after interruption | **SHOULD** | **MUST** | **MUST** | Includes battles while navigating |
| Field-move teaching/use (Cut/Surf/Strength etc.) | Not required | Not required | **LATER–MUST** | Plan and verify context-sensitive game mechanics |
| Dungeon puzzles and long-range world graph | Not required | Not required | **LATER–MUST** | Including Victory Road |
| Rare encounters, Pokédex completion, link trades, speedrun optimizations | Optional | Optional | **OUT / optional** | Not required to defeat Champion |

This is a **capability** inventory, not a guarantee that any particular implementation will use every method or UI flow. Stage 06 must refine these boundaries without bloating the MVP.

## 5. Functional requirements

`MUST` = necessary for the scoped stage or core integrity; `SHOULD` = strongly desirable and explicitly evaluated before accepting omission; `LATER` = required for Champion but not a first-build dependency. `Owner` identifies the research stage responsible for technical design; Stage 07 owns final proof plans. Acceptance evidence is intentionally testable without specifying an unverified frame count or confidence threshold.

| ID | Priority | Requirement | Acceptance evidence / falsifier | Owner |
|---|---|---|---|---|
| **REQ-F01** | MUST | Support an ordinary Pokémon Blue ROM under a declared runtime/version. | Reproducible fresh/playable start, screenshot/observation, and input trace; ROM identity recorded. | 02 |
| **REQ-F02** | MUST | Exclusively execute gameplay progression via controller button inputs. | Action trace shows no state mutation, warp, fabricated battles/items/badges in evaluated episodes. | 02,04,07 |
| **REQ-F03** | MUST | Provide a current observation with data source, freshness, and unknowns distinguished. | A decision-relevant fact can be traced to evidence; unobserved fields not asserted as fact. | 03 |
| **REQ-F04** | MUST | Distinguish normal game modes relevant to active goal (overworld, dialogue, choice, menu, battle, transition/unknown). | Correct actions or safe uncertainty when modes change; no silent choice confirmation. | 03,04 |
| **REQ-F05** | MUST | Expose all Game Boy buttons and bounded waiting/held/released inputs. | Controlled traces prove distinct button states and release on stop. | 02,04 |
| **REQ-F06** | MUST | Every higher-level action returns actual observed result and finite termination/interruption status. | Unexpected door, wall, transition, battle, timeout and action success produce distinguishable results. | 04 |
| **REQ-F07** | MUST | Dialogue can be advanced without skipping decision-critical pages or choices; captured text is qualified by evidence. | Multi-page dialogue and a yes/no prompt retained, with uncertain/incomplete text labeled. | 03,04 |
| **REQ-F08** | MUST | React to movement that turns without moving and to ordinary blocked movement. | Directional test does not loop forever or falsely update location. | 04,07 |
| **REQ-F09** | MUST | Respect one owner for the game clock and single controller writer. | No concurrent emulator-advancement/input races; stale decisions rejected after manual takeover. | 02,04 |
| **REQ-F10** | MUST | Agent chooses next actions from observations, goals, recent outcomes and permitted knowledge. | Logs include meaningful decisions after deviation; policy not only replaying fixed input indices. | 05,07 |
| **REQ-F11** | MUST | Maintain and update relevant task progress, visited knowledge and recent action context. | Subsequent decisions use verified outcomes, not stale assumed milestones. | 05 |
| **REQ-F12** | MUST–Brock | Navigate across maps, recognizing exits/landmarks and interrupted travel. | Reaches new area and recovers from an expected/alternate transition, with trace. | 03,05,06 |
| **REQ-F13** | MUST–Brock | Interact with NPCs, game objects and menu choices contextually. | Completes parcel or similar goal while retaining dialogue/choice evidence. | 04,06 |
| **REQ-F14** | MUST–Brock | Handle wild/trainer battles and observe consequences of moves and turns. | Rival/wild/Brock encounters yield actionable decisions and observed terminal results. | 03,05,06 |
| **REQ-F15** | MUST–Brock | Inspect party/resources and decide whether to continue, prepare or heal. | A low-resource scenario triggers appropriate check/recovery or explicit justified stop. | 03,05,06 |
| **REQ-F16** | MUST–Brock | Suspend a task during interruption and resume or revise after resolution. | Navigation interrupted by battle resumes from actual observed state, not blind next command. | 05,06 |
| **REQ-F17** | MUST | Verify milestone achievement independently of mere tool completion. | Starter in party; Boulder Badge/victory; later Champion victory evidence, each linked to observed state. | 03,07 |
| **REQ-F18** | MUST | Keep emulator, agent memory and plan coherent across intentional save/load. | Restored checkpoint has matching run ID/state and does not double-apply next action. | 02,05,07 |
| **REQ-F19** | MUST | Provide manual takeover and debugging without silently contaminating autonomous evaluation. | Manual input is logged and autonomous labeling changes; agent does not concurrently issue input. | 02,07 |
| **REQ-F20** | SHOULD | Reuse known, validated routines without mandatory LLM decisions for each mechanical step. | A short familiar route/dialogue can execute with feedback and bounded model calls; interruption returns authority. | 05,06 |
| **REQ-F21** | SHOULD | Provide an explicit recovery path for repeated no-progress/ambiguous state. | Repeated unsuccessful actions lead to bounded inspect/replan/abort rather than unbounded repetition. | 04,05,07 |
| **REQ-F22** | LATER | Support item, party and Pokémon-capture management needed by standard full-game progression. | Completing appropriate midgame fixture without direct game-state modification. | 06,07 |
| **REQ-F23** | LATER | Support field moves and puzzle-state actions needed for standard route to Champion. | Surf/Strength and a boulder/door puzzle solved under valid game inputs. | 03,04,06 |
| **REQ-F24** | LATER | Recognize and verify long-horizon prerequisite milestones and final victory. | Progress through badges/prerequisites; Champion confirmation with coherent event history. | 05,06,07 |

**Traceability convention:** Any eventual API/implementation feature must refer back to its REQ-F identifier or to a recorded new requirement approved through the decision process. Not every SHOULD is a release blocker; its omission must have a recorded consequence.

## 6. Nonfunctional and operational requirements

| ID | Priority | Requirement | Verifiable acceptance principle | Owner |
|---|---|---|---|---|
| **REQ-N01** | MUST | Keep dependencies, files and operational services minimal. | Stage 08 architecture justifies every nontrivial framework/service against a simpler Python baseline. | 02,05,08 |
| **REQ-N02** | MUST | Use bounded execution and prevent indefinite waits or action loops. | All operations have explicit termination/failure modes and run limits; Stage 07 calibrates budgets. | 02,04,05,07 |
| **REQ-N03** | MUST | Preserve sufficient observability to diagnose a wrong decision/action. | Action/observation IDs, frame ranges, reasoning-summary/decision source and evidence artifacts. | 02,03,07 |
| **REQ-N04** | MUST | Maintain honest provenance for gameplay state and prior knowledge. | Reports distinguish observed, derived, remembered, prompted, and privileged-only facts. | 03,05,07 |
| **REQ-N05** | MUST | Avoid uncontrolled external expenditure and unreported inference usage. | Log model requests, retries, cost where reliably available, and stop at owner-set budgets. | 02,05,07 |
| **REQ-N06** | MUST | Enable reproducible experiments and comparable attempts. | Fixtures/settings/models/seeds or other relevant nondeterminism recorded; failures included in results. | 02,07 |
| **REQ-N07** | MUST | Preserve ROMs, saves, checkpoints, Git history, secrets and local configuration on rebuild. | Audit/safe migration plan and exclusion rules, with no destructive updates. | 02,09 |
| **REQ-N08** | SHOULD | Prefer cost per successful objective over cost per token/action. | Report successes, calls, latency and repeat loops together; compare alternative decision strategies fairly. | 05,07 |
| **REQ-N09** | SHOULD | Keep observation/inference selective, not high-frequency by default. | Demonstrate perception refresh only at useful state changes or declared inspection points. | 03,05 |
| **REQ-N10** | SHOULD | Keep module contracts small and explicit, with no duplicate owner of gameplay decisions. | Stage 08 review traces every action to one authority and every field to one producer. | 03,04,05,08 |
| **REQ-N11** | MUST | Agent failures must be visible and contain actionable evidence. | Abort/timeout results include responsible stage, last action/observation and reason; never success by absence of exceptions. | 04,05,07 |
| **REQ-N12** | SHOULD | Be practical for local Python/PyCharm/uv workflow and local emulation. | A documented reproducible development/run command and manual debugging path. | 02,09 |

**Numerical targets intentionally unset.** Setting '95% accurate', exact milliseconds, maximum dollars per run or arbitrary 14-A-press ceilings without our hardware/ROM data would be false precision. Stage 07 defines initial candidate gates based on measured baselines, error severity, repetitions, and the owner's acceptable cost/time bounds. Hard invariants—finite termination, no hidden cheats, no undetected choice skipping—do not need an invented numeric performance threshold.

## 7. Observation, knowledge and assistance policy research

### 7.1 Observation tiers (not yet selected)

| Tier | Agent may observe | Benefit | Major limitation / claim |
|---|---|---|---|
| **O0: Pixels-only** | Rendered screenshots and own action history; data inferred from them | Strong visual-agent claim, emulator portable | Heavy vision/text recognition burden; hidden game status not directly observable |
| **O1: Restricted hybrid** | Screenshots plus interpreted tile/sprite data and **read-only UI-equivalent** party/bag/status; provenance per field | Reduces OCR/menu/vision cost while retaining visible-semantic grounding | ROM-specific structured reading; not a screen-only agent |
| **O2: Navigation-instrumented hybrid** | O1 plus approved map ID/coordinates and possibly collision/map metadata | Lower navigation complexity and easier localization | Reduces navigation-perception challenge; must be disclosed |
| **O3: Broad read-only introspection** | O2 plus hidden quest/event flags, RNG or other state not normally visible | Simplifies state interpretation and debugging | Strongest 'oracle' risk; unsuitable as default claim of human-like game understanding |

**Provisional recommendation:** Compare O0 against O1, and O2 if localization remains a costly bottleneck. Prefer the least privileged observation tier that yields robust, low-complexity autonomous progress. Do **not** let the agent see hidden quest/event flags or RNG data by default. O3 belongs to *evaluation/diagnostics*, never silently to the agent. O1's exact field allowlist must be decided in Stage 03 and owner-approved before frozen architecture. Current PyBoy docs show `party`, `inventory` and `money` read-only properties but also powerful write methods, which makes an explicit allowlist essential [S1].

**Decision authority:** Since permitting read-only instrumentation materially changes portfolio claims, final O0/O1/O2 choice is Level C (project owner), not a researcher convenience. The evaluator may independently inspect privileged state to confirm success without providing it to the agent; that must be separated in architecture and logs.

### 7.2 Knowledge tiers (not yet selected)

| Tier | Allowed information | Good use | Claim constraint |
|---|---|---|---|
| **K0: Learned in run** | Screen observations + agent's own memory; no supplied game guide | Strong discovery test, expensive for complex game | Pretrained model background knowledge cannot literally be erased; document model priors |
| **K1: General mechanics prior** | Existing general knowledge of Pokémon rules, types, healing, menus and common gameplay concepts; prior run memory when declared | **Recommended default** for cost-efficient planning | Cannot claim discovery of generic game mechanics from scratch |
| **K2: Static location/quest reference** | Predeclared town/quest topology, item locations, generic written route facts | Faster progress while still dynamically controlling | Must be labeled **reference-informed**; routes not falsely called explored |
| **K3: Live external guide lookup** | Web/wiki walkthrough lookup during run under a declared allowance | Helpful when agent loses long-horizon context | Labeled **externally guided**; retrieval tools/cost/provenance tracked |
| **K4: Prescribed input script** | Exact human- or developer-authored button sequence for the scenario | Useful for regression only | **Never** a valid autonomous planning claim on its own |

**Provisional default for main benchmark:** K1, with explicitly declared model pretraining, and no developer-provided route-specific action scripts or live route lookup. A separate K2/K3 benchmark may be valuable for full-game feasibility. Disallow silently mixing tiers across episodes. Reusing a map/path learned by the agent itself is **memory**, not automatically K2—provided the training/source/run provenance is documented. A fully reset memory with no known local route is a harder evaluation than a resumed knowledge-base run and should be labeled distinctly.

### 7.3 What is permitted in evaluations versus tests

| Mechanism | Autonomous episode | Regressions / research | Requirements |
|---|---|---|---|
| Normal Game Boy presses, model-selected actions | Yes | Yes | Record action and result |
| Read-only PyBoy game data | Only approved observation tier | Yes | Separate access path, provenance |
| Fixed path scripts | No, as main policy; can be low-level known-route skill grounded in already verified state | Yes | Must be interruptible; do not present as planning |
| Manual play/human tactical suggestions | Disqualifies autonomous portion | Yes | Intervention recorded |
| Save-state load | At declared start or coherent crash resume | Yes | Pair emulator + agent/memory state; mark retries |
| Direct warp/item/party/badge/flag mutation | **No** | Only explicit isolated fixture mode | Must never be exposed to agent's gameplay tool interface |
| Post-run hidden-state verifier | Yes, not visible to agent | Yes | Separate authority and no leakage |

## 8. Minimum credible MVP and progression gates

The smallest useful MVP is **goal-directed starter acquisition with closed-loop recovery**, not an entire Pokémon framework. It may use an LLM for novel decisions and deterministic button/dialogue helpers, but its task goal must not be solved by an exact predetermined press list.

| Gate | Demonstrated behavior | Evidence needed | Non-goals at this gate |
|---|---|---|---|
| **G0 — Mechanical integrity** | Playable emulator; manual input; screenshots; saves; bounded button commands | Repeated primitive tests with trace and failures classified | Autonomous planning |
| **G1 — Starter autonomous slice** | Player leaves house, meets Oak, handles cutscene/dialogue, selects starter, confirms party change | `AUTONOMOUS–NEW` attempt plus varied-start/checkpoint cases; decisions/outcomes recorded | World map, resource optimizer, Brock combat |
| **G2 — Basic battle and parcel progression** | Handles rival and ordinary wild battle, travels to Viridian, resolves parcel chain | Multiple episode traces and interrupted route case | Long-horizon puzzle system |
| **G3 — Brock** | Navigates forest/route, manages party/battle resources, defeats Brock | Verified badge/victory + no undeclared help, attempts and costs reported | Full-game completion framework upfront |
| **G4 — Extended self-directed play** | Revisits distant locations, uses items/moves, handles midgame prerequisites | Representative real-run objectives and failure recovery | Champion proof |
| **G5 — Champion** | Secures required progress and defeats final rival in Pokémon League | Verified Champion victory; coherent episode ledger; observed outcome vs privileged confirmation | Postgame Pokédex/Mewtwo or speedrunning |

**Autonomy quality criteria to be tested across gates:** A change in facing should not cause a hard crash; an unexpected legitimate transition should be reported; a hidden/Oak cutscene should not be mistaken for stalled dialogue; a random encounter interrupts travel rather than corrupting route progress; a failed move shouldn't blindly repeat forever; a user intervention must end autonomous scoring. Stage 07 assigns repetitions and thresholds.

## 9. Scenario acceptance tests: behavior, not route overfitting

### SC-01 Facing without moving (historic)
Starting from a legal overworld position, issue a movement intent while the player faces another direction. If the game first turns rather than steps, the controller returns an outcome such as `facing_changed` with actual before/after evidence. Agent/skill decides whether to continue; the location must not be falsely advanced. **Failure:** fixed script records a successful tile move merely because it sent Down.

### SC-02 Door/stairs transition (historic)
Approach a doorway or downstairs tile from an actual playable state. After a bounded input, a map change is returned as `scene_changed`/interrupted navigation rather than fatal 'unexpected map'. Allow scene settling, inspect new observation, then continue. **Failure:** code throws because an exact map ID or displacement was not what a route macro expected.

### SC-03 Oak interception and mixed cutscene/dialogue (historic)
Walk toward the grass trigger in Pallet, see Oak approach, wait through scripted movement when control is disabled, handle text when visible, then allow movement to continue. Record distinct pages and transition events. **Failure:** wait-only loop freezes at dialogue; rapid A-press loop exhausts a press quota before text is ready.

### SC-04 Choice integrity / dialogue provenance
Advance multiple dialogue pages and encounter a nickname or yes/no choice. Stop before selecting unless a currently authorized decision chose a specific option; captured text must be actual observed content or marked unreadable. **Failure:** helper blindly confirms default YES or synthesizes a complete transcript from one frame.

### SC-05 Unscheduled wild battle during a route
While navigating Route 1/forest, an encounter appears. Navigation halts; battle routine executes based on observed battle context; original travel task resumes after battle with re-localization. **Failure:** continuation blindly applies remaining walking inputs to the battle menu.

### SC-06 Battle defeat/low-resource detour
After a difficult battle, the agent inspects party condition and chooses heal, train, switch approach, or stop; does not assert Brock defeated because a button succeeded. **Failure:** battle policy keeps attempting invalid moves or automatically replays the same failed fight indefinitely.

### SC-07 Checkpoint and reset honesty
Save emulator+agent state together, resume without duplicate commands, then separately demonstrate that a human move or fixture edit causes the run label to change. **Failure:** a resumed game uses an old goal/location assumption or reports uninterrupted success after assistance.

### SC-08 Route memory versus exact macro
Compare one previously visited corridor against a run with a temporary obstruction or altered starting orientation. A memory-backed skill observes progress and stops/replans when invalid. **Failure:** fixed direction list executes unchanged despite mismatched position.

These scenarios are requirements tests, **not claims that they have been executed** in the new repository.

## 10. Research evidence and provenance

Research was performed against currently accessible public documentation on **2026-11-03**. No ROM was loaded, no repository checkout was audited, and no PyBoy action/perception benchmarks were run in Stage 01. Version-specific behavior in local setup therefore remains **UNKNOWN / TEST REQUIRED**.

| Ref | Source / evidence classification | Finding supported | Limitation |
|---|---|---|---|
| **S1** | PyBoy Gen 1 wrapper documentation and source — **DOC-VERIFIED**. https://docs.pyboy.dk/plugins/game_wrapper_pokemon_gen1.html ; https://docs.pyboy.dk/_modules/pyboy/plugins/game_wrapper_pokemon_gen1.html | Provides `party`, `inventory`, `money` readers and numerous powerful setter/warp/battle methods | Current published documentation; local installed version and ROM not tested |
| **S2** | pret/pokered original-game disassembly — **SOURCE-VERIFIED**. https://github.com/pret/pokered/blob/master/engine/overworld/auto_movement.asm | Oak approach/route-to-lab involves scripted NPC/player movement; useful concrete source for cutscene tests | ROM edition/checksum differences may affect exact mechanics; no in-emulator test |
| **S3** | pret/pokered Viridian Mart script — **SOURCE-VERIFIED**. https://github.com/pret/pokered/blob/master/scripts/ViridianMart.asm | Parcel progression affects Viridian Mart interaction/event logic | Need ensure exact ROM build when instrumenting flags |
| **S4** | StrategyWiki Red/Blue walkthrough summary — **GUIDE-CORROBORATED**. https://strategywiki.org/wiki/Pok%C3%A9mon_Red_and_Blue/Walkthrough_summary | Pallet → Viridian parcel → forest → Brock; later game requires varied tasks | Community guide, not an API authority or executable navigation spec |
| **S5** | pret/pokered Viridian Forest objects — **SOURCE-VERIFIED**. https://github.com/pret/pokered/blob/master/data/maps/objects/ViridianForest.asm | Forest has entrances, trainer objects and items; supports interruption/test coverage | Does not prove which path an autonomous agent will choose |
| **S6** | StrategyWiki Victory Road — **GUIDE-CORROBORATED**. https://strategywiki.org/wiki/Pok%C3%A9mon_Red_and_Blue/Victory_Road | Strength boulder/switch puzzles are a later capability requirement | Doesn't specify a suitable agent planner/controller approach |
| **H1** | Earlier Pokémon Agent conversation — **HISTORICAL** | Stairs treated as unexpected transitions, repeated movement-not-confirmed, premature dialogue caps, Oak wait deadlock | Reports, not independently reproduced root-cause analysis |

**Relevant external source confidence:** S1–S3/S5 document capabilities and source mechanics; S4/S6 establish representative game task coverage. They do **not** prove the new agent can perform those tasks, and cannot determine acceptable model costs or controller timing.

## 11. Risks, unresolved decisions, and escalation

| ID | Issue / recommendation | Owner / gate | Smallest useful evidence or resolution | Fallback |
|---|---|---|---|---|
| **Q-01 — MATERIAL** | Approve observation tier O0/O1/O2 for main evaluation | Owner after Stage 03, before Stage 08 | Side-by-side perception/control tests; portfolio-claim comparison | Stay O0 until approved or label instrumented baseline separately |
| **Q-02 — MATERIAL** | Approve prior-knowledge tier K1 default and K2/K3 separate tracks | Owner, Stage 01/08 | Review examples of generic knowledge vs specific routes and run labels | K1 no live guide as provisional benchmark |
| **Q-03** | Calibrate which initial title/start flow counts as autonomous | Stage 02, owner for evaluation label | Verify setup helper and documented playable-state checkpoint | Start from a manual-specified playable checkpoint, labeled accordingly |
| **Q-04** | Which facts can be reliably observed or verified, particularly dialogue and badges? | Stage 03/07 | Small labeled screenshot/state corpus + independent verifier | Return uncertain status; visual or manual evaluator verification |
| **Q-05** | What finite budgets and pass-rate targets are feasible? | Stage 04/07 + owner budget | Empirical input calibration and repeated scenarios | Conservative bounded helpers and explicit fail/stop |
| **Q-06** | Can a simple model/policy beat Brock without hidden prewritten route? | Stage 05–07 | Matched checkpoint/autonomous runs and saved decisions | Re-scope skill design; do not relabel scripted solution as autonomous |
| **Q-07** | Are human-memory carryover and agent-learned maps preserved between episodes? | Stage 05/07 | Compare cold memory vs declared warm memory; declare evaluation tiers | Default cold memory for main fresh-start benchmark |
| **Q-08** | What qualifies as compatible crash resume vs deliberate retry? | Stage 02/05/07 | Atomic snapshot/restore test and evaluation protocol | Score restarted run as new attempt |

**No issue blocks Stage 02 runtime research.** O1/O2 and K2/K3 are major Level C approval decisions before their use in final agent-facing contracts. Stage 01 does not assert an approved observation policy or a tested successful run.

## 12. Handoff to later research assignments

| Assignment | Inherited required behavior | Still open for research / decision |
|---|---|---|
| **02 Runtime & Tools** | One emulation clock owner, legal button-only gameplay, versioned checkpoints, manual intervention labeling, safe asset retention | Emulator scheduling, lifecycle API, checkpoint metadata and safe repo reuse |
| **03 Environment & Perception** | Evidence provenance, uncertainty, mode/choice detection, party/progress awareness | Pixel/tile/RAM combination, read-only allowlist, text reliability and verifier separation |
| **04 Controller & Feedback** | Every helper bounded, input release, observed results, transition/battle/choice interrupts | Action schemas, polling cadence, helper choices and calibration |
| **05 Agent & Memory** | Goal-driven decisions, memory coherence, simple deterministic delegation, recovery and budget awareness | Model tiers, trigger logic, memory layout, framework/no-framework comparison |
| **06 Gameplay Capabilities** | Small starter slice → Brock combat/navigation → full-game field moves and puzzles | Which helpers earn their place, route graph abstraction, battle policy sophistication |
| **07 Evaluation** | Episode categories, attempt/intervention honesty, success evidence, varied conditions and all SC scenarios | Quantitative gates, repeat counts, cost caps, verification split, harness implementation |
| **08 Master Spec** | Stage 00 + accepted REQ IDs + decision/open question registers | Resolve competing interface proposals, approve one declared observation/knowledge regime |
| **09 Development Guide** | Verified incremental milestones and no destructive repo migration | Exact task order, Codex skill/tool choices, branching workflow, test commands |

### Proposed register updates

**Decision register:** Add `RQ-D01` through `RQ-D09` with statuses in §1. Owner approval of the autonomy labels and knowledge defaults is requested at Stage 01 review; observation-tier choice may wait for Stage 03 evidence.

**Open questions register:** Add `Q-01` through `Q-08` with owners/evidence/fallback in §11. A later specialist who finds contradictory evidence must propose a recorded amendment; they must not silently alter a Stage 01 `REQ-...` definition.

### Stage 01 exit gate

Accept this stage if the owner agrees that: (1) success claims are labeled by episode, observation and knowledge regime; (2) main product is autonomous, not a fixed input route; (3) legitimate game progression uses buttons only; (4) Starter/Brock/Champion outcomes and required abilities are correctly scoped; (5) each MUST has verifiable evidence; (6) routine variance and interruptions count as normal outcomes; and (7) the remaining material information policy choice is owned and scheduled before tech-spec freeze.

**Recommended gate result:** `APPROVE WITH ONE DEFERRED POLICY DECISION` — accept problem scope and requirement baseline, defer O0/O1/O2 selection until Stage 03 research, and provisionally use K1 for the baseline. This is a recommendation, not an owner approval.
