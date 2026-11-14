# Pokémon Blue Agent — Stage 07: Evaluation, Observability & Feasibility Gates

**Version:** 1.1 — owner-directed milestone/evidence amendment, 5 November 2026  
**Status:** Proposed for owner review. **No emulator experiments, benchmark runs, model calls, or local ROM checks were performed in this stage.**  
**Upstream:** Stage 00 research protocol; Stage 01 requirements/autonomy; Stage 02 single-owner runtime; Stage 03 **v1.2** including approved navigation and resource access; Stage 04 bounded Controller; Stage 05 single-planner/Coordinator and pluggable finished models; Stage 06 v1.1 goal-directed navigation and selective encounter memory.  
**Downstream:** Stage 08 authoritative master technical specification and Stage 09 milestone-based implementation plan.

## 1. Goal, philosophy, and recommendations

The purpose of evaluation is first to establish that the **harness works and fails transparently**, then that it makes **meaningful autonomous progress**, and only later to optimize inference cost, speed and policy choices. This sequence reflects the owner's priorities and does not require an evaluation framework before the first playable vertical slice.

**Recommended minimum:** `pytest` for focused logic/contract tests; a small set of repeatable PyBoy savestate fixtures for integration; append-only JSONL run events; a run manifest; sparse screenshots/structured observation snapshots at significant events and failures; and one short human-readable episode summary. Add visual dashboards, video recording, a model-evaluation platform or extensive A/B campaigns only when direct evidence shows they are useful.

**Hard invariants:** No invisible source-policy escalation, game progression via buttons only, single Runner clock and input owner, action/observation IDs with epoch coherence, bounded retries, honest declaration of human assistance, and no claim that an unperformed experiment passed. The evaluation harness may use privileged emulator data to **set up isolated test fixtures or verify outcomes independently**, but may not feed it into a purported autonomous gameplay policy.

**What is deferred:** optimize step count, model choice, latency, and faint rates *after* reaching reliable functional milestones. Collect cheap metrics from the start to make later optimization possible; do not block implementation on confidence intervals or many complete-game runs.

## 2. Inherited constraints and what this stage must measure

| Decision / constraint | Evaluation consequence |
|---|---|
| Stage 01: starter → Brock → Champion | First *gameplay* milestone starter, preceded by a directed engineering navigation smoke test; checkpoint skill tests must not be relabeled full-run success |
| Stage 02: one PyBoy owner, coherent saves | Verify frame/epoch continuity, mode transfer, manual takeover and restoration |
| Stage 03: approved read-only map ID/X/Y | Test source correctness at movement/warps/encounters; do not leak collision, warp destinations or semantic place IDs |
| Stage 03 amended: on-demand UI-equivalent party/bag/money | Test field allowlist, freshness, battle synchronization, normalized values and no hidden stats/flags |
| Stage 04: bounded actions with normal interruptions | Test buttons, turning, movement, text pagination, choice protection and honest stop reasons |
| Stage 05: strategic planner + deterministic Coordinator | Test local continuation, specialist escalation, loops, memory updates and policy/backend substitution |
| Stage 06: goal-directed exploration | Test directional prioritization and useful deferred leads; do not reward exhaustive map clearing |
| Stage 06: strategic battles, selective memory | Test meaningful defeat report → revised plan, not fabricated learned information or a per-wild-battle memory explosion |
| No LangGraph, no model training | Do not introduce workflow frameworks or training datasets/pipelines as release prerequisites |

**Requirements traceability:** Tests below cover Stage 01's REQ-F01–F24 and REQ-N01–N12 by behavior. Stage 08 must produce a one-row-per-requirement matrix mapping each exact requirement ID to one or more tests/evidence, and flag omissions rather than claiming this research report proves coverage. Representative critical mappings: `REQ-F02` → T07-01/17 (inputs), `REQ-N02` → T07-02/06/12 (bounded behavior), `REQ-N03/N04` → T07-15/17/19 (trace/provenance), `REQ-N05/N08` → T07-20 (cost), `REQ-N06` → T07-18 (reproducibility), `REQ-N11` → T07-12/19 (failure reporting).

## 3. Evaluation levels and reproducible run categories

**Level A — static/contract tests (frequent, fast):** Pure Python test doubles and recorded synthetic/real observations validate state machines, action/result validation, policy denial, model-output validation, route graph updating, task nesting, no-progress handling, and memory semantics. These tests do not prove the emulator behaves that way.

**Level B — emulator integration and feasibility spikes (early):** Pinned ROM + PyBoy, curated save-state scenarios, bounded inputs, real read-only observation capture. A handful of repeated normal and adverse cases prove a proposed helper is credible; calibrate relevant timing across realistic text speeds/facing/animations. Repeat only when the signal is noisy or the implementation changes.

**Level C — short closed-loop autonomous episodes (milestone gates):** First run a **directed navigation smoke test**: from a new game leave home, reach outdoors and enter a different building. Then evaluate broad-goal gameplay where obtaining a starter, winning the first battle, delivering Oak's parcel, catching a Pokémon and later achievements are Agent-reported milestones rather than forced subgoals. Also test healing detours, encounters, first gym and eventually Brock. These use approved Agent decisions and do not substitute authored button routes for planning.

**Level D — comparative benchmarking (later):** Once a baseline can reliably achieve the goal, compare a different model/policy under matched starts, observation/knowledge policies and allowed interventions. Report actual completion and costs; never use the lower token price of a failed policy as evidence of superior efficiency.

### Episode labeling (inherits Stage 01)

- `AUTONOMOUS-NEW`: starts at a documented ordinary playable start; no human gameplay help after start; record whether intro was skipped by setup.
- `TARGETED-AUTONOMY-TEST`: one explicitly stated bounded capability goal (e.g. leave house and enter another building), with no scripted route; not evidence of full-game autonomous goal selection.
- `AUTONOMOUS-CHECKPOINT`: autonomous from a declared immutable checkpoint; proves a limited capability, not fresh-to-Champion completion.
- `SCRIPTED-REGRESSION`: fixed sequences validate Controller only.
- `INSTRUMENTED-FIXTURE`: fixture creation may use privileged emulator editing, never a gameplay success demonstration.
- `MANUAL-ASSISTED`: any human rescue, manual button press, next-route instruction or mid-run injected tactical hint; retain the result but exclude from fully autonomous numerator.
- `GUIDED-EXTERNAL`: externally provided routes/guides. Must be labeled and cannot masquerade as discovered map knowledge.

Each run additionally declares `observation_policy`, resource allowlist revision, `knowledge_tier` (K1 general game knowledge is permitted), ROM hash/edition/language, PyBoy version, checkpoint manifest, seed/settings if controlled, engine/backend configuration and scenario ID. Record human intervention and restore events. Checkpoint retries are **new attempts** unless an evaluation protocol explicitly allows coordinated crash-recovery continuation with no game-state editing.

## 4. Observability: smallest useful evidence chain

One JSONL record per *meaningful boundary*, not per emulator tick. Recommended events: `run_start`, `observation`, `action_requested`, `action_completed`, `skill_status`, `mode_or_location_changed`, `task_suspended`, `task_resumed`, `memory_patch`, `planner_invoked`, `model_request_completed`, `milestone`, `warning_or_failure`, `checkpoint_saved`, `checkpoint_restored`, `manual_takeover`, `run_end`, `milestone_candidate`, `milestone_confirmed`, `milestone_checkpoint_failed`, `metrics_snapshot`. Some can be merged if that produces clearer logs.

Each event should carry:

| Group | Required minimum | Reason |
|---|---|---|
| Identity/timeline | UTC timestamp, run ID, monotonic event index, epoch, emulator frame | Correlates exactly which game state a decision saw |
| Decision | Task/skill ID, goal ID, action ID, source policy/engine where relevant | Separates bad goal, bad local policy and bad input execution |
| Inputs/result | Relevant observation ref, requested controller action, terminal reason, observed outcomes | An `A` press is not proof that a conversation ended |
| Evidence/provenance | Before/after observation IDs, frame artifact refs/hashes when retained, source/quality/unknown flags | Distinguishes observed fact from a guess |
| Models (when used) | Capability, model/provider ID, request ID, observed token usage/cost when available, latency, retry/error | Honest comparison of interchangeable finished models |
| Run state | Assistance/intervention flag, checkpoint and manifest ID, parent task and suspension reason | Supports resumption and reproducibility |

A **milestone** record must distinguish Agent recognition from confirmation: store candidate kind, evidence observation refs, run/epoch, metric snapshot ID, checkpoint generation/manifest ID when committed, and `pending_review`/`confirmed`/`save_failed` status. The Agent or Coordinator requests this report; it does not fabricate numerical counters or directly write PyBoy state. The Runner/Logger captures counts and writes a compatible save atomically at a safe boundary. A post-run privileged verifier may confirm independently without sending its judgment back into gameplay.

Only the IDs and fields that apply to the event need appear. Don't store entire hidden model chain-of-thought; record a compact **decision rationale or chosen policy**, validated arguments, relevant memory references and observed outcome. Log cost as `reported`, `calculated_from_versioned_price` or `unknown`; do not silently replace missing provider usage with zero. **All controller buttons and frame counts are measurable locally.** Billed amounts and model token accounting depend on the provider response and should be marked accordingly.

### Illustrative failure record — not an executed trace

```json
{
  "event": "action_completed",
  "run_id": "demo-run-7",
  "event_index": 88,
  "epoch": 2,
  "frame": 4240,
  "goal_id": "reach_viridian_center",
  "task_id": "follow_known_route_4",
  "action_id": "act_87",
  "observation_before": "obs_86",
  "observation_after": "obs_88",
  "action": {"kind": "step", "direction": "north"},
  "termination": "interrupted",
  "outcomes": ["battle_started", "route_paused"],
  "nav_before": {"map_id": 5, "x": 9, "y": 12},
  "nav_after": {"map_id": 5, "x": 9, "y": 12},
  "source_policy": "O1-NAV+RES-approved",
  "evidence": ["frames/obs_88.png"],
  "note": "Expected wild-battle interruption, not a controller failure"
}
```

The event/field names are **candidate shapes**, not final schemas. `map_id`/coordinates and frame values are illustrative; they do not describe a recorded Pokémon state. The example deliberately separates the Controller's stop reason from the observed game outcome.

### Retention and files

Start with `runs/<run_id>/manifest.json`, `events.jsonl`, `summary.json` and an `evidence/` folder for frames near transitions, critical choices and errors. Reuse compressed screenshots/structured observations where sufficient; don't capture full video continuously. Keep savestate fixture files out of Git by default if bulky or ROM-dependent; small safe metadata/manifests may be versioned. Preserve original ROMs, existing saves and `.git`. Introduce event-volume caps/retention after observing storage rather than before knowing data rates.

## 5. Minimal test matrix — behavior that must not regress

For each test: fix starting state (or create a declared fixture), run bounded instructions, inspect allowed input/output evidence, and distinguish acceptable uncertain results from unsafe invented success. IDs are proposed and will be reconciled with earlier `RT-T..`, `ENV-T..`, `CTL-T..` and `GSK-..` IDs in Stage 08; avoid duplicating the same emulator fixture for each stage.

| ID / priority | Starting state and variable | Acceptable outcomes | Unacceptable outcome / evidence |
|---|---|---|---|
| **T07-01 P0** | Known scene, button primitives; several press/release durations | Valid release, monotonic frame, documented action result | Stuck held key, unintended repeated presses; input/frame trace |
| **T07-02 P0** | Facing opposite desired direction, one `step`; altered facing | `turned_only` or observed move; bounded return | Falsely assert moved one tile; before/after nav + frame |
| **T07-03 P0** | Wall / temporary NPC obstruction | `blocked` / `no_progress` / `uncertain`, limited retry | Mark permanent wall from one failed attempt; observation and path patch |
| **T07-04 P0** | Walk a short known corridor (e.g., five cells), then ordinary door | Reach target or stop on actual transition with evidence | Overrun door, miss mode change; action timeline |
| **T07-05 P0** | Downstairs and building exit, varied approach/facing | Normal map change and refreshed `(map_id,x,y)` | Fatal exception on valid transition, stale coordinates; map/epoch trace |
| **T07-06 P0** | Mom dialogue at different text speeds and prompt blink phases | Pages observed in order, partial/gaps marked, helper terminates | Repeated A skipping pages, invented missing dialogue; text captures |
| **T07-07 P0** | Oak approaches, talks, walks, triggers interior text | Alternating wait/advance and final mode evidence | Wait forever for map while ignoring dialogue; action/session log |
| **T07-08 P0** | YES/NO, naming keyboard, unreadable cursor | Correct verified selection or explicit uncertainty/stop | Auto-confirm default, unverified character, out-of-date menu instance |
| **T07-09 P1** | Wild encounter during path following | Suspend navigation, resolve/exit encounter, reacquire position | Send movement into battle, resume stale action; task chain |
| **T07-10 P1** | Explore toward north goal, visible unused east branch | Follow relevant north lead; remember east without clearing it | Blindly explore all branches as target; spatial-lead log |
| **T07-11 P1** | North route blocked; prior recorded east lead | Bounded recovery then reconsider alternative or replan | Infinite retry or erase lead; route and escalation events |
| **T07-12 P1** | Healing interrupts exploration; wild battle interrupts healing | Correct nesting/unwind, verify healing, resume or replan | Drop original task, fake healing, unbounded loops |
| **T07-13 P1** | Important trainer/gym loss and later retry | Compact evidenced opponent lessons → changed preparation/tactics | Inject unseen roster or record 'defeated gym' on loss; memory patch |
| **T07-14 P1** | Routine encounters vs important loss | Resource updates each time; lasting semantic battle memory only when useful | Permanent verbose per-turn memories for routine fights; size audit |
| **T07-15 P0** | Source-policy negative fixture with hidden data canary | Authorized nav/resources only; no enemy hidden data/collision/flags | Canary in model input, log prose or action policy; field audit |
| **T07-16 P0** | Save/restore, unexpected blackout, epoch change | Coordinated emulator+Agent state or explicit invalidation/recovery | Continue old action after restore; checkpoint manifest |
| **T07-17 P0** | Manual takeover or stale/out-of-epoch model output | Old decision rejected; authority transferred safely | Apply button after manual state change; input log |
| **T07-18 P1** | Same checkpoint replay and varied text speed/encounter | Traceable settings; differences explained, not hidden | Claim identical causal run after different state/seed |
| **T07-19 P0** | Inject unknown extraction, model error, network timeout | Finite failure/uncertain result with evidence and responsible layer | Success by silence; arbitrary timeout inflation |
| **T07-20 P1** | Model backend/decision policy swap on matched state | Validated actions, model+usage+latency+outcome recorded | Wrong schema silently executed, incomparable unreported policy change |
| **T07-21 P1** | Player party/bag/money requested mid-route and after battle | Allowed normalized current projection or explicit unavailable; menu fallback | Hidden DV/stat experience, stale HP as current; capture evidence |
| **T07-22 P1** | NPC gives contradicted directional information | Claim recorded with attribution; observed evidence can override | Unverified NPC statement frozen as truth; memory provenance |

**Test ownership:** Runner/Controller own 01–08, 16–17 and 19; Environment owns 06–09 and 15/21 evidence; Coordinator/Agent own 09–14 and 22; evaluator owns 18/20 and attribution. The coordinator is accountable for cross-module cases. No separate testing service is necessary.

### Owner-directed additional progression/evidence tests (v1.1)

These extend, rather than replace, `T07-01…22`. Keep the first test **prior to the starter gate**.

| Test | Requirement and evidence | Unacceptable result |
|---|---|---|
| **T07-23 — Navigation smoke (P0, M05)** | Autonomous Agent starts from declared fresh playable new-game state with directed objective “leave starting house and enter a different building”; observes home→outdoor→different indoor scene with approved map IDs/X/Y, actual scene evidence and no authored route | Mistakes downstairs for leaving house; uses a preset button route/hidden map names; claims success after merely reaching outdoors |
| **T07-24 — Milestone recognition and persistence (P0, M06+)** | Agent proposes starter/first-win/parcel/first-catch event from observed evidence; runtime records status and unique event identity, snapshots metrics and commits paired PyBoy+Agent+runtime+metrics checkpoint; restore matches | Model's unsupported assertion is treated as verified; no checkpoint despite `saved=true`; reused stale observation or duplicate milestone counted twice |
| **T07-25 — Metrics accounting (P0, M04+)** | On a controlled trace, counters agree with recorded attempted inputs, confirmed coordinate movements/warps (separately), emulated frames, elapsed wall time including inference waits, faint/blackout events and reported/estimated/unknown provider charges; checkpoint restore does not double-count | LLM-estimated numeric counters; restart adds prior totals again; unknown inference cost reported as zero |
| **T07-26 — Broad objective integrity (P0, M06+)** | Main run gets only game-completion objective and general K1 knowledge; event vocabulary is for reporting only; separate fixture tests labeled `TARGETED-AUTONOMY-TEST`; all manual assistance exposed | Framework injects ordered starter→win→parcel→capture action goals; combines different checkpoint starts as one uninterrupted run |

**Evidence procedure:** The Agent announces a candidate, the runtime performs a safe exact-state save, and an allowed-observation or isolated reviewer confirms independently. Record `pending_review` if evidence is insufficient; a failed checkpoint must not masquerade as successful. A genuine milestone may happen earlier/later than the engineering milestone that first implements reporting for it; do not require fixed gameplay order.

## 6. Small feasibility spikes before large implementation commitments

These are **proposed experiments**, not results. A spike is a narrow proof of a risky assumption, never a complete replacement agent. The first implementation can start with simple direct/primitive behavior and introduce extra work only if an experiment justifies it.

| Spike | Input / method | Compare or vary | Decision evidence and stopping rule | Fallback |
|---|---|---|---|---|
| **SP-01 PyBoy control** | Simple saved scenes, explicit pulse/tick/release, scripted short waits | Held frames, rendering and local frame sampling | No stuck inputs; distinguish turning, moving and event sampling; stop when representative cases behave consistently | Single-press primitives, reduced action horizon |
| **SP-02 Dialogue/menus** | Labelled Mom/Oak/choices/naming sequences from real ROM | Direct frame interpretation vs one narrow validated glyph/tile decoder | Correct critical text/selection or explicit unknown; do not approve if choices are silently crossed | One-page controller returns with manual-debug evidence; improve extractor |
| **SP-03 Location/resources** | Known on-screen position and party/bag/money before/after actions | Approved structured read vs UI-visible ground truth | Field consistency, snapshot freshness, policy leakage tests; stop on incompatible ROM profile | Position unknown + shorter reinspection; UI read fallback for resources |
| **SP-04 Short route recovery** | Known traversed route; scripted encounter/obstruction fixtures | Goal-aligned leads vs undirected clearing; varied starts | Reached/blocked honestly; can store branch and backtrack; no loop | Smaller navigation steps, planner escalation |
| **SP-05 Save/restore and ownership** | Matched emulator/Agent snapshot; model wait/manual takeover | Resume, invalid epoch, action replay | No stale controls or mismatched memory; terminate on mismatch | Restore last coherent bundle and invalidate derived caches |
| **SP-06 Observation cost** | Labelled short actual sequences; same decision context | Direct model vs local structured extraction + model fallback; only add O0 challenger if useful | Critical error, coverage, calls, measured usage/latency plus code burden | Simpler working treatment; targeted extraction repair |
| **SP-07 Policy routing** | Known choices/short plans, valid structured candidates | Deterministic vs Jev vs small finished LLM where suitable | Track invalid selections, escalation, latency and true task progress; don't crown winner on a few impressions | Deterministic baseline or strategic planner |
| **SP-08 Gym adaptation** | A declared staged gym-loss checkpoint with only observed enemy facts | Baseline preparation vs policy incorporating previous loss report | Memory fact correctness and materially changed, valid next plan; no unseen data injected | Strategic planner reviews short factual report |

**Approximate scope:** Each spike should fit in a small test harness plus a short curated set of scenarios. Begin with a few qualitatively different cases; select repeat counts and numerical targets *before* a reported benchmark, not after seeing favored results. Evidence can include event traces and one or two frames per pivotal boundary. Inference experiments should have explicit owner-set spend caps. Stop and narrow the investigation when the proposed approach leaks privileged state, crosses a critical choice without evidence, or requires growing bespoke machinery for little improvement.

### Selection rule for unknown technologies

1. **Reject unsafe or invalid** approaches (source leak, unbounded actions, hidden choices, incoherent state, untraceable human assistance).
2. Among plausible methods, require adequate *coverage* as well as correctness: a detector returning `unknown` at every decision is not useful.
3. Compare end-to-end successful tasks at comparable context, controller and prior knowledge, rather than isolated model-token prices.
4. Prefer fewer dependencies and simpler code when gains are small or uncertain. Leave thresholds configurable until measured; owner approves material policy changes.
5. A failed spike causes a documented downgrade/fallback and targeted amendment, not silent replacement of the full architecture.

## 7. Milestone evidence and gates

| Gate | Minimum credible proof | What it does **not** prove |
|---|---|---|
| **E0 Runtime/Controller** | Reproducible boot, primitive buttons, freeze/restore, correct handling of transition/dialogue examples | Unsupervised Pokémon intelligence |
| **E1 Directed navigation smoke** | From a declared new-game playable start, Agent exits starting house, travels outdoors, enters a *different* building with no fixed button route (`T07-23`) | Any ability to complete the game's quests; this is a directed capability test |
| **E2 Broad-goal starter and early milestones** | Agent instructed to beat the game, not to obtain starter/parcel/capture individually; acknowledges starter, first battle victory, parcel delivery and capture from observed progress with evidence and checkpoints (`T07-24/26`) | Game completion or guaranteed ordering of events |
| **E3 Stable local skills** | Known-route travel, local unknown branch choice, battle interruption/recovery, healing and menu choice handled from checkpoints without rescue | Cross-region autonomy from fresh start |
| **E4 Brock** | Unassisted autonomous episode reaches/defeats Brock with authenticated badge/victory evidence and complete run metadata; separate recovery/loss test | Complete game; statistically reliable win rate from one success |
| **E5 Champion** | One coherent autonomous start-to-Champion run with genuine required progression; no privileged progression mutation, intervention or undisclosed guide; final victory evidence | Generalization to all ROMs or seed conditions |

**Acceptance priorities:** (i) no policy/safety violations; (ii) bounded observable behavior; (iii) goal completion; (iv) repeatability over meaningful variations; (v) lower steps, fainting, cost and wall time. For hard safety invariants (e.g., no default choice confirmation under ambiguity), require no observed violation in the relevant regression suite and investigate any failure. That is a project gate, **not a statistically established universal zero-error rate**. For success rates, propose a small pilot once implementation works, then run varied starts or stochastic encounters and report numerator, denominator and scenario mix. Exact repeated-run thresholds require owner-approved time/spend constraints and Stage 09 planning.

**Restored episodes:** A coherent checkpoint resumed after process crash can preserve an autonomous claim if no human gameplay mutation or hidden information entered and the timeline is auditable; disclose the restoration. A deliberate rewind to retry a failed encounter is a distinct attempt and may not be quietly scored as a single first-try success.

## 8. Essential metrics, precise meanings and optimization later

**Owner-directed recording rule:** Runtime instrumentation maintains cumulative counts continuously; the Agent recognizes meaningful achievement events and asks for a `milestone_report` based on actual observations. At a safe Runner boundary, save the counter snapshot and coordinated emulator+Agent state together, then return an authoritative checkpoint/evidence reference. Do not train an LLM to estimate counts. Periodic timer/action-count snapshots can be diagnostic, but cannot replace event-triggered milestone records. Start with local JSONL and sparse files, no eval infrastructure.

| Metric | Definition / caution | When to optimize |
|---|---|---|
| Milestone completion | Verified objective, run category, success/attempt count | Immediately record; primary outcome |
| Steps | Confirmed player-coordinate transitions; also report attempted directional actions and map transitions separately | After reliable navigation |
| Other actions | Button pulses, dialogue pages, menu commands and waits separately; do not conflate with steps | Later efficiency |
| Fainting | Number of party Pokémon faint events, plus party blackouts tracked separately | After basic battle success |
| Inference cost | Reported API spend or versioned-estimate with explicit missing-data handling; per model and total | Measure immediately; optimize later |
| Model activity | Planner/quick-decision/interpretation call count, retries, invalid outputs, latency | Measure immediately; optimize later |
| Wall-clock duration | Actual elapsed including API waits, emulator execution, recovery and tool overhead; optionally break down phases | After basic autonomy |
| Emulated time | Frame count and frame advances, separate from wall-clock | Timing/calibration |
| Recovery | Expected interruptions handled, retries, escalations, loops and abandoned attempts | Reliability from early milestones |
| Engineering burden | Nontrivial dependencies, custom adapter/code upkeep and fixture maintenance | Whenever adopting a new component |

Don't collapse these into a single arbitrary score. `cost per successful milestone` is meaningful only when success rate and failed attempts are included. A faster brittle agent can be worse than a slower reliable one; a no-risk navigation policy can be ineffective if it never achieves the goal. Progress first, then compare tradeoffs.

## 9. Honest model/policy comparisons (post-baseline)

Keep **observation policy, knowledge tier, goal, initial checkpoint conditions, Controller and evaluation criteria** matched when comparing decision engines. Pin recorded model IDs, provider/model routing preferences and prompts/configuration where feasible, including pricing basis/usage provenance. A changed model may change its reasoning quality while preserving interface compatibility; do not assume output format compatibility guarantees success.

When model routing changes during a live run for recovery, log the switch and treat the run as a multi-policy configuration; don't report it as a clean single-model benchmark. Prefer comparisons on precollected, frozen decision contexts first, then short closed-loop tasks; early offline choice accuracy alone cannot prove navigation or battle outcomes. Include invalid calls, timeouts and failures, not only successful samples.

The default experiment order is **direct capable model baseline → add one targeted deterministic/specialist enhancement → keep only if measurable value**. Do not implement a large matrix of model combinations or train new models. Future comparisons can evaluate a specialist battle model/backend by injecting the same *permitted* information and swapping only the battle policy, retaining high-level strategic preparation consistently.

## 10. Failure attribution and escalation from tests

When a run fails, first locate the earliest trustworthy divergence:

1. **Runtime:** frame advance, incorrect button release, mode handoff or corrupted checkpoint.
2. **Observation:** stale or missing text, wrong cursor, invalid map/HP field, fabricated entity identity.
3. **Controller:** action request valid, but pulses/monitor/stop reason incorrect.
4. **Skill/Coordinator:** correct observation and action feedback, but task progress, route selection or resumption was wrong.
5. **Planner/Policy:** valid state, but strategy, choice, goal or use of memory was poor.
6. **External model/provider:** timeout, malformed output, cost or unavailable API; distinguish from wrong strategic answer returned in valid format.

Use the last evidence-backed correct state and first incorrect decision to attribute a primary cause; record secondary contributing causes and `unknown` when evidence is insufficient. A regression case should be added for the first understood failure, not just a bigger generic timeout. No self-reported model confidence substitutes for correct observations or proven success.

## 11. What blocks the master spec vs. what blocks implementation

**Must resolve before Stage 08 can become authoritative:** Inconsistent ownership of the game clock; ambiguous game-state authorization; conflicts between Stage 03 observation data and Stage 04 action contracts; contradictory task nesting/return semantics; undocumented way to detect/represent unknown observations; no definition of autonomous versus assisted success; an unbounded high-level helper contract. These are *design contradictions*, so lack of real emulator access is not an excuse to leave them unresolved.

**May remain explicit implementation-gated spikes:** Exact frame durations, actual position-reader addresses/profile, Gen I text decoder correctness, recorded model performance, source-projection synchronization, practical reliability on diverse saved states, and cost/latency. Each must have a smallest experiment, responsible engineer, failure fallback, and milestone before which it must pass. No claim these have been experimentally validated in the design phase.

**Revision trigger:** If a required primitive cannot safely terminate; an approved reader cannot work on the selected ROM; repeated extraction errors cause unchosen choices; or source restriction makes goal progress impossible at acceptable complexity, the owning engineer presents evidence and one simpler alternative. Level B small corrections can proceed provisionally with a recorded amendment. Level C information-policy changes, new framework adoption, material scope/cost changes require owner decision. Level D destructive operations or fabricated evidence must stop.

## 12. Practical test workflow and reporting

- **Every focused code change:** run the relevant unit tests and controller/adapter contract checks; do not replay the full game.
- **After risky interaction/runtime changes:** run the small saved-state regression set that exercises that behavior (Mom, Oak, stairs, choices, battles, restore).
- **At milestone completion:** conduct a declared closed-loop autonomous episode; save manifest, event summary and evidence of completion/abort; identify any manual rescue.
- **Before a meaningful performance/model comparison:** freeze starting conditions and criteria; track end-to-end success as well as price, steps, fainting and elapsed time.
- **During development:** use a local CLI, pytest, Python objects, JSONL and optional screen artifacts. CI is worthwhile for fast no-ROM logic tests; emulator integration may stay local if the legal ROM and large state files cannot be shared. Never commit proprietary ROM bytes or secrets.

**A compact engineering report** per milestone should list implementation change, tests actually run (command/result), observed milestone outcome, major unknowns, source-policy changes, cost when measured, and recommended next action. This fulfills Stage 00's autonomy protocol without generating an unnecessarily elaborate documentation pipeline.

## 13. Adversarial review and handoffs

| Tempting shortcut | Why rejected | Correct response |
|---|---|---|
| Count completed action requests as task success | Button execution is not objective evidence | Require actual observed position/menu/battle/party/milestone change |
| Raise dialogue A-press limits until Oak works | Risks skipping choices and loses error localization | Calibrate printing/waits; return uncertainty with evidence |
| Explore every frontier to be safe | Wastes time and violates owner goal-directed navigation | Directional intent + remembered alternate leads |
| Read raw memory to make perception easier | Leaks hidden information, changes benchmark | Approved map/X/Y + filtered player resources only; seek approval for more |
| Write long battle diaries on every wild encounter | Overloads memory and planner contexts | Keep concise routine outcome; meaningful trainer/loss reports |
| Use a high win rate from hand-edited battle fixtures as autonomy proof | Privileged start conditions undermine progression claim | Label fixture result; use clean autonomous episodes for milestone claims |
| Require a large eval platform before gameplay | Distracts from harness objective | Small logs and decisive regression tests; optimize later |
| Treat one success as proof of reproducibility | Misses nondeterminism and sensitivity | Report it as a demonstrated episode; repeat later with varied conditions |

**Recommended design decisions for Stage 08 (all provisional pending integration):**

| ID | Recommendation | Status, review/evidence owner |
|---|---|---|
| D07-01 | Minimal pytest + JSONL + selective evidence, no platform/dashboard initially | Proposed; Stage 07 → 08/09 architect |
| D07-02 | Four test levels with capability tests before long autonomous runs | Proposed; evaluator and implementation lead |
| D07-03 | Preserve run category, observation/knowledge policy, checkpoint and intervention identity | Inherited requirement; owner/evaluator |
| D07-04 | Make action termination and observed outcome independently traceable | Inherited Stage 04 requirement; Controller/evaluator |
| D07-05 | Track milestone progress, attempted/confirmed steps, fainting, inference cost and wall time from day one | Owner preference; add lightweight instrumentation |
| D07-06 | Defer broad model/RL benchmarking until reliable progression | Owner priority; no training allowed |
| D07-07 | Test goal-guided branch selection, relevant lead recall, selective battle memory and authorized resources | Stage 06 owner-approved amendments; GSK-19–22 |
| D07-08 | Directed building-to-building smoke test precedes starter; broad-gameplay goal thereafter | Owner-directed Stage 09 correction; T07-23/T07-26 |
| D07-09 | Agent-recognized milestones trigger Runner metric snapshots/coherent checkpoints, with independent verification | Owner-directed Stage 09 correction; T07-24/T07-25 |

**Open questions:** exact budgets and repeated-run thresholds belong to Stage 09 planning once baseline performance is measured; whether game-display text and coordinates are sufficiently stable is an empirical implementation gate, not a new design question; the master spec must define how to reconcile all prior test IDs without copying redundant suites. No input is required from the owner to proceed to Stage 08 research review.

## 14. Sources, provenance and limitations

Primary documentation inspected on **4 November 2026**:

- **PyBoy API:** https://docs.pyboy.dk/api/pyboy.html — input press/release, `tick`, `save_state` and `load_state` mechanics, but not observed correctness in the user's installation. [S1]
- **PyBoy Gen I wrapper:** https://docs.pyboy.dk/plugins/game_wrapper_pokemon_gen1.html — party/inventory/money reading and privileged fixture helpers; adapter policy must filter it. [S2]
- **PyBoy worked Pokémon example:** https://docs.pyboy.dk/wiki/examples/pokemon-gen-1.html — useful fixture approaches, not a legal source of gameplay shortcuts. [S3]
- **pytest parametrization:** https://docs.pytest.org/en/stable/example/parametrize.html — scenarios can be small, named and repeatable. [S4]
- **pytest temporary files:** https://pytest.org/en/latest/how-to/tmp_path.html — isolated storage for manifests/logs/restore tests. [S5]
- **Project source:** Stage 00–06 approved/provisional domain specs, v2 Assignment 07 and the owner's latest decisions — establishes requirements and historical failure scenarios, not experimentally verified gameplay. [P1]

Documentation capabilities must not be reported as test results. No emulator was run, no game ROM or local repo was inspected, and no API spending occurred during this Stage 07 research task.
