# Pokémon Blue Agent — Spec Digest (design v1.1, condensed)

Condensed from the original design in `docs/design/` (Stages 00–09, ~560 KB). Read this instead of the full folder; open a stage document only for the section you need. Authority: `DESIGN_AMENDMENTS.md` > this digest > Stage 08 master spec (architecture, information policy) > Stage 09 (build order) > Stage 07 (tests) > Stages 00–06 (rationale). Where this digest conflicts with the amendments, the amendments win (notably: observation policy v1.3, simplified contracts, milestone order, models config).

## 1. What and why
- A small, inspectable, cost-conscious Python harness in which one agent plays Pokémon Blue in the PyBoy emulator through Game Boy buttons only. Portfolio piece for agent/ML engineering: the harness is the project, not model training.
- Goals: goal-directed autonomy (not a scripted walkthrough). First substantial milestone: defeat Brock. Long-term: defeat the Champion.
- The previous attempt failed on: stairs transition treated as fatal, turn-vs-move confusion, fixed A-press budget on Mom's dialogue, deadlock in Oak's mixed walk/talk cutscene. These are mandatory regression scenarios.
- Owner priorities: simple engineering, easy maintenance, reliability and progress first, optimisation later, low token and model cost.

## 2. Binding decisions (M08-01..15)
1. One Python application. The Runner is the only holder of PyBoy and the only thing that presses buttons or advances frames.
2. Environment, Controller, Agent are logical modules, not processes.
3. Game state changes only through button input. Test-only mutation is isolated.
4. Observation policy O1-NAV (now v1.3, see amendments A2).
5. No collision maps, routes, map names, warp tables, hidden flags, hidden opponent data, RNG, future dialogue.
6. One strategic planner (LLM, called only when needed) + deterministic Coordinator + skills + agent-owned memory.
7. Finished, swappable models only; no training or fine-tuning. OpenRouter first; role-based config (amendments A11).
8. Navigation: BFS over confirmed traversals; goal-directed exploration; remember unvisited leads; no exhaustive frontier sweep.
9. Battle: strategic (encounter plan) + tactical (one legal action per turn); compact memory after important fights; a loss changes the next attempt.
10. Interruption, suspension and resumption belong to the Coordinator, with bounded retries.
11. Persistence: Python records + JSON snapshot + append-only JSONL log. No database, no LangGraph, no dashboard.
12. Track actions, steps, faints, model cost and time from the start; optimise later.
13. Fresh codebase. Do not read or reuse the old project. Never touch its repo, ROMs, saves.
14. Main runs get one goal: "Play and beat Pokémon Blue". Only the M05 smoke test gets a directed goal. Starter, first win, parcel, first catch, Brock are events the agent recognises and reports, never injected sub-goals.
15. The agent proposes milestone candidates; deterministic code counts metrics and writes the matching checkpoint.

Knowledge tier K1: general Pokémon knowledge allowed; no supplied routes or button scripts.

## 3. Observation policy
See amendments A2 (v1.3). Summary: screen frame + tile buffer, `map_id/x/y`, `in_battle`, `player_facing`, and on-request party/bag/money. Everything else denied. The map id is an opaque key; the agent learns what each place is, who NPCs are, and which paths exist.

## 4. Module ownership
| Module | Does | Never does |
|---|---|---|
| runner | boot/stop, modes, press/tick/release, frozen capture, epoch, checkpoint | planning, semantics |
| environment | `observe(request)` on a frozen capture: text, menu, mode, nav, resources, unknowns | pressing buttons, advancing time |
| controller | `execute(action)`: bounded primitives and short helpers, truthful result | strategy, pathfinding, battle choices |
| agent/coordinator | task stack, dispatch, progress monitor, escalation, model calls | touching PyBoy |
| memory | working / spatial / semantic / episodic, with evidence and status | being the source of truth for emulator state |
| skills | navigation, interaction, healing, battle: propose next action or status | sending inputs, reading raw RAM |
| models | `plan`, `choose`, `interpret` adapters with usage reporting | side effects |
| evaluation | fixtures, post-run verifier, metric summaries | informing the live agent |

Modes: headless agent by default, `--watch` window optional, manual play as a separate command from a checkpoint (A4). Game time advances only inside a bounded Runner command; model waits do not tick.

## 5. Contracts (simplified per A3)
- Reference: `(epoch, step)`. Epoch increments on restore/takeover; stale actions rejected with zero inputs.
- Observation: mode ∈ overworld, dialogue, choice, menu, battle, transition, unknown; text lines; visible options; selected option (`null` = unknown, never "first"); nav with status `current | transitional | unknown | unavailable`; requested resource groups; issues.
- ActionRequest: kind, args, limits (max_frames, max_no_progress_frames, max_presses).
- ActionResult: `termination, reason, outcomes, frames, inputs, before, after, text_pages, choice, issues`.
- Termination ∈ completed, interrupted, no_progress, budget_exhausted, uncertain, rejected, emulator_stopped, fault. Termination (why the controller stopped) and outcomes (what happened in the game) are separate. `interrupted: battle_started` is a correct return, not an error.
- Three separate levels of "completed": controller operation, skill task (checked against evidence), milestone.
- TaskRecord: id, kind, objective, parent_id, status, target, completion evidence, resume context, limits; small parent-linked stack, one active leaf.
- SkillOutcome: status, next action or observation request, memory patches, reason.

## 6. Controller actions (built in this order)
- `press` (8 buttons, explicit hold and release) and `wait` (finite, may stop on change).
- `step(direction)`: outcomes turn_only, position_changed, scene_transition, battle_started, no_progress, uncertain. Never assume one tile from an input count. One failed step never marks a permanent wall.
- `advance_one_page`: record the visible page, wait for credible readiness, at most one justified A, inspect. No universal "ready" bit; the arrow blinks and some waits have no arrow.
- `select_visible_option(label)`: confirm only with a verified cursor on the target; otherwise return uncertain.
- `advance_until_boundary`: optional later; stops at choice, naming, unknown mode, transition, battle, gap, budget.
- Forbidden fixes: adding more A presses, inflating timeouts, expected-map assertions.

## 7. Agent behaviour
Escalation order: (1) continue known task with deterministic policy; (2) small extra observation or bounded local recovery; (3) cheap model for an ambiguous discrete choice; (4) strategic replan on contradiction, repeated no-progress, important new information, trainer loss, blackout, new major objective; (5) honest blocked/failed stop.
- Planner is not called per tile, per frame, or after every routine heal or wild battle.
- Model output is a proposal; the Coordinator validates schema, option membership, current epoch, legal action, budgets. One malformed-output retry; never repeat a game action because of a network retry.
- Progress monitor: repeated (task, map, position, mode, action) signatures and retry budgets.
- Milestones (M06): agent proposes candidate with evidence → deduplicate → metrics snapshot + coordinated checkpoint at a safe boundary.

## 8. Memory
- Working: goal, task stack, last results, budgets.
- Spatial (A5): per-map visited grid, blocked moves per direction, observed warp/door links, goal-relevant leads.
- Semantic/gameplay: NPC/building hypotheses, services, attributed dialogue claims ("NPC said X" is a reported claim), important encounter profiles.
- Episodic: significant events and failure summaries; detailed history stays in JSONL.
- Decision-relevant facts carry source and status (observed, inferred, reported, superseded, unknown). Party/bag facts go stale after battle, heal, purchase, item use. After blackout or unknown warp, re-read position first.
- Planner context is a bounded view (current frame + ASCII known map + short summaries), never the whole history.

## 9. Skills
- Navigation: known destination → BFS on the grid with a checked step loop. Unknown destination → goal-aligned leads; record other leads without following them. Blocked → bounded retry, try saved leads, then escalate. Reverse of a ledge or warp is unknown until traversed.
- Interaction: approach, press A, read only observed pages, stop at choices; the agent chooses, the controller selects.
- Healing: go to a previously discovered Center, interact, verify HP by a fresh read, resume the parent task.
- Battle: one legal action per turn from visible battle state, own resources, K1 mechanics and observed opponent facts. Important trainer loss → compact `EncounterReport`; next attempt must use it. Routine wild fights leave minimal memory.
- Interruptions: battle during navigation; healing during exploration; battle during healing (nested, unwind in order); blackout invalidates route and triggers replan.

## 10. Checkpoints, logs, labels
- Checkpoint at a safe action boundary: `emulator.state`, `agent.json`, `runtime.json`, `metrics.json`; written to a new folder, never overwriting the last good one. Restore loads emulator and agent state together and bumps the epoch.
- Run folder: `manifest.json`, `events.jsonl`, `summary.json`, `milestones.jsonl`, sparse `evidence/`.
- Counters kept by code, never estimated by a model: attempted actions, confirmed steps, map transitions, frames, wall time, faints, blackouts, model calls/tokens/cost (reported, estimated or unknown), recoveries.
- Episode labels: AUTONOMOUS-NEW, AUTONOMOUS-CHECKPOINT, TARGETED-AUTONOMY-TEST (M05), SCRIPTED/REGRESSION, MANUAL/ASSISTED, INSTRUMENTED-FIXTURE, GUIDED-EXTERNAL; plus observation policy, knowledge tier, model config, text speed.

## 11. Build order
See amendments A6 for the current order. Regression set R01–R12 in A7.

## 12. Things left to experiments
PyBoy version and button timing; map/x/y reader correctness through warps and battles; party/bag/money normalisation; text decoder and readiness; structured output per model; learned navigation quality; battle competence; checkpoint recovery; cost and latency. None has been run yet.

## 13. Change control
Owner grants broad engineering autonomy with after-the-fact reporting (see `CLAUDE.md` working rules). Ask first only for: widening what the agent may read, spending money, destructive actions, heavy dependencies. Never: cheating via RAM writes, fabricated test results.
