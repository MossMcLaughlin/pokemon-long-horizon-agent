# Pokémon Blue Agent — Stage 05: Intelligence, Planning, Memory and Decision Engines

**Version:** 0.2 — revised discussion draft; model-training scope resolved by owner, remaining architecture provisional  
**Research baseline:** 3 November 2026; **owner clarification integrated:** 4 November 2026  
**Upstream:** Stage 00 charter/research protocol, Stage 01 provisional requirements and K1 knowledge, Stage 02 single-owner runtime, Stage 03 v1.1 O1-NAV approval, Stage 04 provisional bounded controller  
**Downstream:** Stage 06 gameplay skills, Stage 07 experiments, Stage 08 integrated architecture, Stage 09 implementation guide  
**Scope:** Research, candidate interfaces and evaluation design. No ROM, repository, model, or controller experiments were run.

## 1. Question, purpose, and executive decision

**Question:** How can a single autonomous agent choose sensible goals, remember what it learned, carry out long sequences of gameplay, recover from interruptions, and finish Pokémon Blue at minimum complexity and cost?

**Recommendation (PROPOSED):** Start with **one logical agent** implemented as a small Python goal/task loop, supported by a **policy router** that delegates familiar subtasks to deterministic algorithms and invokes models only for decisions that cannot be made reliably from the current state and knowledge. Memory consists of a small working state, learned spatial/semantic world graph, event log, and a few provenance-linked gameplay facts. Use **only existing pretrained/finished models as interchangeable inference backends** when model judgment is useful; never train or fine-tune models for this project. Prefer deterministic policies where sufficient. Do not begin with multiple independent model agents, a graph framework, or a custom learning pipeline.

This is **not** a recommendation that all intelligence be LLM-driven. For this project, agent autonomy is the control of **goals, decisions, learning and adaptation**. The machinery performing a routine action can be a deterministic algorithm, a pretrained specialist/decision model, or a general language/vision model as appropriate. Model capabilities vary; plug-in compatibility does not imply equal performance.

**Non-negotiable boundaries inherited from earlier stages:**

- The Runner is the only emulator-input/frame owner. The Agent never receives PyBoy/raw RAM or bypasses Controller, and may inspect only Stage 03-approved data.
- `O1-NAV`: read-only current numeric map ID and local X/Y may be used, when validated; those identifiers **do not** supply semantic names, collision graphs, unseen rooms, destinations or routes.
- User-owned party/bag/money fields remain a **restricted on-demand candidate** and should not be treated as globally approved by the navigation decision alone.
- The Controller executes bounded actions and reports actual outcomes, including interruptions, uncertain text and unconfirmed movement. It does not manage the task stack or choose strategy.
- Agent knowledge may include Stage 01 K1 general Pokémon mechanics. Externally supplied full routes, scripted progression, hidden quest state and walkthrough-derived location maps are not automatically authorized.
- No model-call-per-frame or model-call-per-tile requirement. No uncontrolled gameplay side effects in model retries.
- **Owner-approved scope:** No training, fine-tuning, reinforcement-learning updates, imitation learning, weight adaptation, or custom dataset-building for training. Evaluation datasets, recorded traces and semantic memory updates remain allowed. Existing pretrained checkpoints or hosted models may be used without changing their weights.

## 2. Provenance and evidence status

- **SOURCE-VERIFIED:** TypeSafe Jev offers text/JSON-input Choice, Score and Noul decision primitives via Python SDK. It cannot consume game images directly. Current official pricing shown on 2026-11-03 is $0.042 per million input tokens, output free; network latency, retries, upstream extraction, and pricing changes matter. [S1, S2]
- **SOURCE-VERIFIED:** LangGraph supports stateful long-running execution and persistence, but is an orchestration dependency rather than a better decision model. [S3]
- **SOURCE-VERIFIED:** PyBoy supports save/load states, a useful prerequisite for replayable experiments; pairing those with Agent memory is our responsibility. [S4]
- **PROPOSED:** The decision router, tasks, memory record shapes, budgets, examples and evaluation gates below.
- **TEST REQUIRED:** End-to-end success, pretrained model task accuracy, structured-output reliability, inference latency, local Mac inference feasibility, semantic memory accuracy, provider interchangeability and comparative cost. No model training is in scope.

## 3. Responsibilities and decision horizons

The Agent owns **one authoritative interpretation of progress** and delegates execution; specialist models are *advisers/policies*, not autonomous emulator operators.

| Horizon | Example question | Owner | Candidate decision engine | Update frequency |
|---|---|---|---|---|
| Strategic | “How do I prepare to defeat Brock?” | Agent planner | General text LLM, possibly smaller model when validated | New major goal, milestone, invalidated plan |
| Tactical | “Do I need healing before the gym?” | Agent task policy | Heuristic or expected-value rule; off-the-shelf typed/text decision model if rules fail | At subgoal and relevant changed resource evidence |
| Local navigation | “Move to known `(map_id,x,y)` destination” | Stage 06 skill using Agent's learned map | BFS/Dijkstra/A*, bounded Controller actions | Cheap feedback between short segments |
| Local interaction | “Advance this observed text page” | Controller | Deterministic state-aware button helper | After each changed page or interruption |
| Discrete semantic choice | “Which of these visible, verified options advances the goal?” | Agent | Rule for trivial cases; Jev/small text model; planner when context complex | At actual choice boundaries |
| Unexpected state | “Battle appeared while traveling” | Agent event arbiter | Deterministic event classification if evidence certain; model only for ambiguous meaning | Every action-result boundary |
| Perception | “Who is this character / what does this new room imply?” | Stage 03 supplies evidence; Agent infers meaning | Existing memory/templates; VLM for ambiguity or new visual semantics | New entity/scene or uncertain interpretation |
| Memory consolidation | “What do we now know about the town?” | Agent memory manager | Deterministic patch for measured facts; occasional semantic LLM extraction | Meaningful new evidence, not every frame |

Do not define a separate **LLM controller**. The Controller is already a bounded deterministic tool. Delegating local execution does not mean establishing a second free-running agent with its own inconsistent memory.

## 4. Minimal control flow and agent ownership

Use one Python coordinator/agent loop, not multiple processes:

1. Receive one accepted `ObservationRef` and the previous `ActionResult`. Reject stale timeline epochs, disallowed sources and unobserved claims.
2. Apply **factual memory patches** grounded in reliable Environment/Controller evidence (position changes, text actually captured, acquired party data under policy). Mark uncertain/stale facts rather than invent completion.
3. Let the **event arbiter** classify interruption and detect invalid preconditions (battle, choice, transition, repeated no-progress, stale position). This step is deterministic when the event is explicit, otherwise may return `inspect`.
4. If the active task was interrupted, push/retain a bounded **suspended task record** and switch to a suitable recovery task. A new strategic model call is not mandatory for every wild encounter.
5. If the active task remains valid and has a known local policy, **continue the task locally** using Stage 06 skill/Stage 04 Controller with bounded observations.
6. Otherwise determine whether a cheap rule can choose the next safe action. If there are a few credible candidates and semantics are not trivial, use a small decision model *when evidence indicates it is more reliable than a rule*. Escalate to a text LLM for goal selection/plan construction or a VLM when new visual meaning is needed.
7. Validate any model-generated decision against the **currently allowed actions**, current observation epoch, required preconditions, budget and information policy. The Runner applies only the already-validated accepted action.
8. After execution, return to step 1. Persist at explicit consistent task/checkpoint boundaries.

**Important separation:** The router chooses which policy to consult; a policy proposes a decision; a validator rejects invalid actions; the Controller performs only accepted operations. An LLM returning syntactically valid JSON does **not** prove its choice is correct or its input perception is true.

### Candidate policy router (not production code)

```text
if observation_is_stale_or_incoherent: INSPECT_OR_ABORT
elif clear_interrupt_event: SWITCH_TO_RECOVERY_POLICY
elif active_skill_valid_and_local_action_known: CONTINUE_DETERMINISTIC_SKILL
elif one_verified_safe_choice_remains: USE_RULE
elif decision_is_bounded_and_specialist_is_validated: ASK_SPECIALIST
elif semantics_require_new_visual_interpretation: ASK_VLM
else: ASK_GENERAL_PLANNER
```

The router is **not** a trained model and must remain simple deterministic dispatch initially. It may invoke an existing pretrained model to resolve an ambiguous routing decision, but it will not itself be trained.

## 5. Research comparison: finished intelligence mechanisms

This project researches **inference and orchestration**, not learning model parameters. All model candidates must already be trained and ready for inference. A model may be open-weight/local, hosted via API, a specialized typed decision service, or an existing off-the-shelf model exposed by a compatible adapter. Candidate quality is tested on actual decisions without adapting weights to the evaluation set.

| Mechanism | Strong candidate use | Why it may win | Tradeoff / fallback | Initial status |
|---|---|---|---|---|
| Rules / bounded state machines | Mechanical continuation, clear menu choices, interruption recognition | Zero inference cost; inspectable | Unsupported states must abstain/inspect | **Default** |
| BFS / Dijkstra / A* | Routes across places and edges the Agent actually learned | Fast deterministic route computation | Does not invent unknown connections | **Default** |
| Tabular expected-value logic | Simple healing, risk, or battle tradeoffs using allowed state | Transparent numeric calculation | Depends on accurate mechanics and current resources | **Default candidate** |
| Existing pretrained typed-decision model (e.g., Jev) | Choice or score over explicit candidate actions | Constrained output, potentially cheap | Requires accurate text/context and network access | **Benchmark challenger** |
| Existing compact text LLM | Short tactical decisions, classification of semantic situations, bounded options | Could handle multiple kinds of decision using one model | Accuracy/latency must be measured | **Benchmark challenger** |
| Existing general text LLM | Novel quest meaning, goal planning, replan after surprises | Broad reasoning and contextual flexibility | Can hallucinate; higher inference cost | **Strategic baseline** |
| Existing VLM or vision encoder | Unfamiliar sprite/building or ambiguous UI interpretation | Reuses learned visual representations without project training | Image interpretation cost; no guaranteed NPC identity | **On-demand challenger** |
| A published pretrained game/battle policy, if genuinely suitable | Narrow action choice with compatible inputs and allowed observations | May be fast and specialized | Availability, compatibility and provenance uncertain; do not assume one exists | **Optional, research only** |
| LangGraph / multi-agent orchestration | Durable branching at task boundaries | May simplify complex recovery | Added framework/state overhead | **Defer** |

**Explicit exclusions:** Building training corpora for classifiers, fitting decision trees or regressions, tuning model weights, PPO/DQN training, online bandit parameter updates, and imitation-learning pipelines. Existing models originally trained using these approaches are allowed **only if ready to use as-is** and compatible with the project's input policy.

### Which decisions earn a model?

1. **Known-route navigation:** no model; use a learned-world graph plus bounded controller steps.
2. **Routine battle move selection:** first use allowed game facts and expected-value/rule calculation; compare with an existing pretrained text/typed decision model if a rule is demonstrably inadequate.
3. **Routine verified menu choices:** exact context rule when unambiguous; Jev or a small pre-existing text model when options require semantic judgment.
4. **Escalation/replanning:** rule-based first; a pretrained text decision model can advise when a bounded classification is ambiguous, with inspect/replan as possible outputs.
5. **Previously unseen people/buildings:** match to observed memory and display evidence; request an existing VLM/vision encoder only when semantic identity matters and cannot be established cheaply.
6. **New strategic goals and quest interpretation:** general text LLM baseline; compare finished smaller text models on the same held-out situations.

**Key distinction:** The Agent can learn the world by writing new facts, routes and NPC relationships to **memory**. That is online knowledge acquisition, not statistical fitting or weight updates. Prompt engineering, few-shot examples, retrieval and memory summaries are allowed; record relevant prompt/config revisions for reproducibility. We should log discoveries, not create a model-training program.

### Plug-in model requirements (architectural constraint)

A provider's model name alone does not identify its role. Separate three narrow inference tasks from the provider adapters: `plan` (goal/subgoal or recovery proposal), `choose` (one choice from a bounded supplied list, including `inspect` / `abstain`), and `interpret` (text/image semantic facts with evidence). A single model may implement several tasks; an incompatible model need not implement all three. Deterministic policies require no provider adapter.

- **Model task request:** task type, approved observation references, compact relevant memory, candidate options/constraints when applicable, desired response shape, and call budget/timeout. For visual tasks, an optional frame/crop reference drawn only from permitted observation sources.
- **Model task response:** structured proposal, abstention/uncertainty when supported, evidence references, provider/model/revision identity, latency and billed usage if available, validation status. The planner and Controller cannot treat an unvalidated model response as an action.
- **Adapter responsibilities:** translate internal task requests to provider-specific message or SDK formats, normalize outputs, handle timeout/retry/error and record usage. It must **not** add privileged game observations, rewrite goals or issue controller actions.
- **Compatibility:** validate model capability for each task (text, image, structured candidates); define fallback for missing or malformed output. Swapping to another supported backend changes configuration, not Agent/Controller logic. Avoid designing a universal multi-provider abstraction beyond two real backends' needs.
- **Evaluation:** model A and model B receive the same policy-compliant task information and goal. Compare task success, safety/abstentions, latency, total cost and engineering burden. Do not claim that a plug-in model will necessarily succeed at the same rate.

## 6. Agent data and memory ownership

Use Python objects/dataclasses plus readable JSON snapshots and an append-only JSONL event log. Consider SQLite only when the number/complexity of queries grows; no vector database by default.

| Memory type | Minimal contents | Update method / evidence | Why needed |
|---|---|---|---|
| Working state | Goal, active task, phase, last few outcomes, pending decision, model budget | Deterministic after result and approved semantic plan patch | Small prompt context and coherent execution |
| Spatial | Nodes indexed by **opaque numeric map ID + local coordinates**, observed traversable edges, warps/doors, landmarks | Confirmed movement/actions with source, uncertainty | Repeat trips without re-exploration; no hidden map import |
| Semantic | Learned place names/functions; NPC identity hypotheses; dialogue/quest facts, source and evidence | Agent inference from visible text/scene/interaction; may request model patch | Remember Center, Mart, Oak, rival, objectives |
| Gameplay | Known party/bag/resource state with capture frame/policy, stale flag | Requested authorized Environment observation; invalidate after relevant events | Heal/battle/item decisions with minimal inspection |
| Episodic | Action, observation refs, outcome, goal/task, model/policy, relevant failure | Append at action boundary; compact indexes for recent events | Audit, recovery, evaluation fixtures and debugging |

**One source of truth:** Store the factual evidence record separately from a semantic interpretation. Example: `map_id=17` was observed; `map_id=17 is Viridian Pokémon Center` is a learned semantic claim supported by a seen nurse or signage, not an Environment label.

A memory fact should have an optional `{source_ref, acquisition_policy, observed_at, status}` and may be tagged `observed`, `inferred`, `prior_K1`, `disputed` or `stale`. Not every scalar needs a verbose wrapper in memory; group provenance by event or resource capture. Unknown means unknown.

### Model-readable context selection

Provide only: active goal/subgoal and completion condition; current compact observation; relevant map fragment and known landmarks; latest 3–10 *salient* action outcomes; relevant quest/party facts and source quality; candidate actions and their constraints. Do not send an unbounded history or every traversed tile.

After major dialogue/quest changes, a small semantic patch can be proposed by a language model and **validated against the quoted observed text and current evidence**. Position and state updates should never require an LLM memory rewrite. Stale data must be highlighted to policy consumers, not silently promoted to current.

### Save / restore

A checkpoint includes (or links using one identifier): emulator save bytes, timeline/epoch, working state, active/suspended tasks, learned world facts and the relevant observation/event cursor, agent policy/model versions and RNG/replay metadata where applicable. If a restore recreates a game state but not the Agent's matching memory, refuse normal continuation or reinitialize/inspect explicitly. Never infer completed side effects solely from a model request log.

## 7. Planning, tasks and interruption design

Use **bounded hierarchical tasks** (often called skills/options): `objective`, `preconditions`, `current_phase`, `destination`, `completion_evidence`, `failure/interrupt_conditions`, `resume_policy`, `budget`. An Agent-created task can invoke Stage 06 routines, which invoke Stage 04 bounded actions. The planner controls *which task* and *why*; the skill decides the next local action within a documented goal.

### Suspension rule

A task is not destroyed when an unexpected mode appears. Save its current phase, last confirmed location, intended destination, relevant route evidence and stop reason. Execute a recovery task (e.g., battle handling); then re-observe and decide `resume`, `replan_local`, `replan_global`, or `abandon`. Keep one-level task suspension initially; use a stack only if actual nested interruptions require it.

A wild battle during known-route navigation does not automatically need a strategic LLM call: the event is recognized, the battle policy runs, and on battle completion the current `map_id,x,y` is read afresh. The navigator recomputes its path from the new location (possibly unchanged). A blackout or quest-changing outcome does require goal validation.

### No-progress / loop detection

Monitor repeated observation/action pairs, failure counts, changing coordinates or task progress, budget and error modes. The same sprite frame in a moving animation or a repeated dialogue string is not by itself a loop. Escalation should be: reobserve; try one bounded local alternative if justified; mark local task blocked; strategic replan when the objective or route is invalid. Do not solve persistent failure by endlessly increasing press counts.

### Candidate task/decision records (illustrative, not final contracts)

```json
{
  "goal": {"id": "g_brock", "objective": "defeat Brock", "complete_when": "verified gym victory/badge"},
  "task": {"id": "t_heal", "kind": "visit_known_center", "phase": "travel", "target": {"learned_place_id": "center_1"}},
  "suspended": {"task_id": "t_explore", "resume_location": {"map_id": 12, "x": 5, "y": 9}},
  "observation_ref": {"epoch": 2, "observation_id": 101},
  "policy": {"engine": "deterministic_navigation", "version": "candidate-v1"},
  "next": {"tool": "step", "direction": "up"},
  "reason_summary": "Following a previously observed traversable edge"
}
```

Do not include hidden reasoning traces in logs; store a compact rationale, evidence references and the policy/model selected. Task IDs and semantic location names here are learned agent records; numeric map values are illustrative.

## 8. End-to-end examples and escalation boundaries

### Example A: Known route to a Pokémon Center

1. Agent has already learned a Center's function through visible interaction, recorded its map/door, and explored a route. User-facing party data is last known low or Agent has strong basis for healing; refresh source if information has become stale.
2. Planner sets `visit_known_center`, pauses active exploration and records the resume objective/location.
3. Local navigation computes a path through **observed** connections using BFS (or Dijkstra for weighted hazards) and issues short Controller steps. The navigation data confirms the map ID/local coordinates; no calls to a strategic LLM at each tile.
4. At the building, a learned interaction policy invokes bounded dialogue actions, stopping on uncertain choices. Confirmation of healing comes from visible evidence or an approved current resource observation, not from the mere fact that a routine returned.
5. Route planner recomputes the way back (not necessarily reverse button history) and resumes exploration if the objective remains valid. A new model call is justified only if new semantics or a blocked route require it.

**Success criterion:** Fewer expensive planner calls than a per-tile LLM baseline, no hidden map data, and correct goal resumption after healing. **Failure condition:** unknown route, lost place identity or unverified healing → inspect/replan, not claimed success.

### Example B: Wild encounter while returning

1. Controller's route step returns an explicit `battle_started` event and bounded stop. Agent freezes the travel task, retaining destination, context and the last accepted observation.
2. If it is a familiar wild battle and available battle data is sufficient, run the deterministic battle policy (fight or flee); request a model only if outcome risk or move semantics exceed the policy's documented scope.
3. On battle end, obtain a **fresh** Stage 03 navigation observation and resource data if the approved policy permits and it is relevant. Check whether the player is still in the expected area; if blackout/transition occurred, do not resume the previous path blindly.
4. Recompute a path from confirmed current position, resume travel, or request a new tactical/strategic plan when location or goal assumptions are broken.

**Escalation:** game mode definitely battle → no LLM required to identify event; unknown enemy move or menu layout → perception/small decision model; unexpected loss of key Pokémon or changed milestone condition → strategic LLM replan. Model outputs do not independently trigger buttons.

### Example C: New NPC and novel quest clue

1. Environment supplies a new sprite appearance/candidate and displayed text (if decoder validates it). The Agent may identify a probable NPC from an existing observed fingerprint/context. If genuinely novel, use a VLM on the current frame only if visual distinction matters.
2. A text LLM interprets novel dialogue as a possible quest clue and proposes a minimal semantic memory patch with text evidence.
3. Agent accepts only verified text-grounded facts and updates its plan when appropriate. It does not use unseen ROM script text or a premapped NPC ID/name database as observation.

## 9. Model access, validation and budgets

Apply the small role-specific inference contracts in Section 5. Provider adapters handle transport, not gameplay intelligence. Each request specifies a configured finished model, approved evidence/context, a task-specific structured schema, candidate choices where relevant and a cost/timeout budget; the response returns a normalized proposal or explicit failure/abstention with usage metadata. The model's output is **advice** until the Agent validator checks current observation ID/epoch, candidate set, preconditions and budget.

Models are selected based on **measured task success and overall run cost**, not advertised token prices alone. Track: cost including retries/fallbacks and upstream perception, wall-clock latency, specialist coverage, number of LLM/VLM calls, actual interventions, task completion, repeated-state loops and wrong irreversible choices.

Default routing proposal:

- `LOCAL_RULE`: deterministic first for verified familiar transitions.
- `PRETRAINED_SPECIALIST` / `TYPED_DECISION`: only if an existing model passes a specialist benchmark, with `inspect_again` / `replan` available as candidates.
- `GENERAL_TEXT_MODEL`: novel goal/quest, plan invalidation, or ambiguous high-impact decision.
- `VISUAL_MODEL`: novel/ambiguous appearance, not generic navigation when O1-NAV is valid.

If the provider/API is unavailable, the game must not advance via guessed decisions: persist/coherently pause at a safe boundary. A fallback provider requires equivalent allowed inputs and validated outputs; no automatic hidden-state escalation. Set wall-clock/token budgets and retry limits in run configuration, calibrated during Stage 07, not guessed into permanence here.

## 10. Compare minimal, cascade and framework implementations

| Architecture | Benefits | Added costs | Adoption rule | Recommended now |
|---|---|---|---|---|
| **A. Plain Python loop + one general model** | Smallest complete experimental baseline, easiest to debug | Potential too many model calls; little specialization | Use first to measure needs | **Yes, baseline** |
| **B. Python loop + policy router + optional pretrained specialist** | Moves repeatable decisions to appropriate existing models or deterministic methods | Routing tests, model availability/accuracy and a small adapter boundary | Include rules immediately; add a model *per demonstrated task class* after fair benchmark | **Yes, but specialists conditional** |
| **C. LangGraph / multi-agent** | Durable graph workflows and stateful specialist dispatch | Framework complexity, checkpoint coupling, duplicated memory, more model calls if poorly designed | Consider only if B becomes hard to maintain or measured gains justify it | **No initially** |

A framework is neither a trained model nor a required condition for multiple decision engines. A single Python agent can invoke many algorithms. If LangGraph is later adopted, it should wrap the *task-level planner*, not tick each emulator frame; paired emulator/Agent checkpoints are still necessary. [S3]

## 11. Evaluation experiments to hand Stage 07

No benchmarks are claimed. Establish the tests before selecting specialist models.

| ID | Experiment | Compared approaches | Primary evidence / failure modes |
|---|---|---|---|
| AG-T01 | Planning baseline from known opening checkpoints | Single text LLM planning vs rules for simple cases | Completion, model calls, cost, repeated choices, intervention |
| AG-T02 | Known-route travel with interruption | BFS/learned graph vs per-step model policy | Completion after battle, route regressions, calls per trip |
| AG-T03 | Battle selection at matched states | Rule/expected value vs Jev vs existing compact text model | Wrong/unsafe moves, win/escape rate, resource spend, latency |
| AG-T04 | Decision-router accuracy | Simple dispatch rule vs existing typed/text decision model | Accurate escalation, false-confidence failures, abstain rate |
| AG-T05 | Quest semantic interpretation | Small text LLM vs general planner | Correct source-grounded memory patches, hallucinated milestones |
| AG-T06 | Visual semantic recognition | Memory/template vs on-demand VLM | Recognition of *novel* NPCs/buildings without leaked hidden labels |
| AG-T07 | Task suspension and resume | Deterministic task record and local replan | Correct center detour, blackout handling, coherent goal return |
| AG-T08 | Memory provenance and checkpoint consistency | Real save/restore and stale-resource scenarios | No cross-epoch leakage or false-current memory |
| AG-T09 | No-progress and failure escalation | Rules versus specialist router | Bounded loops, justified LLM calls, correct stop conditions |
| AG-T10 | End-to-end architecture comparison | A baseline vs B measured on matched held-out game sequences | Success rate, dollar cost and wall-time per successful task, code burden |
| AG-T11 | Provider/model swap and adapter compliance | Two finished models through one role interface, same prompts/state | Contract adherence, output validity, task success, usage and fallback behavior |
| AG-T12 | Optional local model study | API text model vs on-device small model on same prompts | Accuracy, wall latency, RAM, power/cpu burden, deployment complexity |

Use fixed checkpoints and comparable K1 knowledge. Hold out complete trajectories/locations from prompt/rule tuning and model selection; do not allow adjacent frames or near-identical scripted states to contaminate evaluations. **No model fitting or fine-tuning occurs.** Use identical Controller semantics across comparison arms. Record model IDs/revisions, prompts, calls, failed runs, abstentions and interventions. Model-reported confidence is not a guarantee of correct perception or choice.

**Specialist adoption gate (PROPOSED):** A specialist must beat the simpler reference on held-out *completed tasks* (or provide a critical reliability improvement), stay within latency/cost budgets, and reduce net engineering/operating burden. Set numeric thresholds after representative baselines with the owner; do not invent a universal percentage before seeing task variance. Where observed differences are small, prefer fewer dependencies.

**No-training scope gate:** A proposed component requiring training, fine-tuning, reward optimization, classifier fitting or model-weight changes is out of scope, regardless of potential research value. A **pretrained** narrow policy may be evaluated if its inputs are compatible with the approved observation policy and its integration costs are justified.

## 12. Risk, adversarial review and design amendments

| Challenge | Finding | Resolution |
|---|---|---|
| “More agents means more intelligence” | Additional agents duplicate memory/coordination and may create conflicting emulator actions | One logical Agent; multiple callable policies, one writer |
| “Use a model for every choice” | Many choices are trivial mechanical continuations | Deterministic rule when evidence is unambiguous |
| “A small model is always cheaper” | Provider latency, fallback, validation and routing can erase token savings | Compare total cost per completed goal |
| “Use model confidence to auto-confirm menus” | Self-confidence can be high on wrong text/cursor evidence | Require verified UI context; abstain or re-observe |
| “Memory can grow as a conversation” | Costs expand; stale facts persist without correction | Structured memory + retrieval of salient facts |
| “If route is known, replay exact buttons” | Battles, moving NPCs, one-way ledges and transitions invalidate open-loop replay | Short closed-loop route segments + re-localize |
| “RL will solve all battles naturally” | Project-specific RL training is explicitly excluded | Use deterministic battle logic or a suitable existing pretrained model only |
| “Coordinates identify locations” | O1-NAV map ID is deliberately opaque | Semantic identification remains Agent-owned |

**AM05-01 (Level B, proposed):** Stage 03/04 must keep stable event and position evidence sufficient for closed-loop task management; no additional source permissions. **AM05-02 (owner scope decision, accepted):** Training/fine-tuning any models is excluded; finished models must be swappable without game-loop modifications. **AM05-03 (Level B):** Semantic fact writes must include evidence and stale/unknown state without requiring a model every time. **AM05-04 (Level C, deferred):** Major extra cloud spend, expansion of observation permissions, or LangGraph adoption requires documented justification and approval.

## 13. Decisions, unresolved questions and handoff

| ID | Decision | Status / owner | Experiment, fallback |
|---|---|---|---|
| D05-01 | One Agent with explicit goal/task/memory and policy router | **Proposed**, owner/architect | AG-T01/T07/T10; fallback plain single-model loop |
| D05-02 | Deterministic BFS/routes and mechanical task policies | **Proposed**, skills owner | AG-T02; fallback agent replan when graph invalid |
| D05-03 | General text model at strategic boundaries, VLM on demand | **Proposed**, architect | AG-T05/T06; fallback pause/inspect on uncertainty |
| D05-04 | Use pretrained typed/text/vision models only, with narrow swappable task adapters; no model training | **Owner-approved scope**, engineer to verify adapters | AG-T03/T04/T11; default rules/general planner |
| D05-05 | Agent-owned spatial, semantic, working and episodic memory | **Proposed**, architect | AG-T07/T08; coordinated checkpoints |
| D05-06 | No LangGraph/multi-agent initially | **Proposed**, owner/architect | Revisit if task flow becomes a maintenance problem |
| D05-07 | Exclude custom RL, supervised training, fine-tuning and online weight adaptation | **Owner-approved scope** | AG-T11 adapter swap; deterministic/default model fallback |

**Resolved owner decision:** The project is a harness/inference engineering exercise, not a model-training exercise. All models are finished, swappable components; the Agent may update external memory but must not train model parameters.

**Other unknowns (nonblocking):** The actual Mac chip/RAM for local inference; representative evaluation scenario coverage and rare game decisions; uncertainty/error costs of the selected text and semantic perception; acceptable trial budget. Stage 07 can measure these after baseline traces exist.

**Stage 06 handoff:** Design reusable skills around `goal/task/observed state`, not fixed route scripts; implement learned-world pathfinding, conditional battle/heal policies, menu and NPC interactions, and generic interruption/resume preconditions. Only Controller sends buttons.

**Stage 07 handoff:** Benchmark each finished model adapter against the cheapest adequate deterministic rule and general-model baseline. Fix source-policy treatment, model/prompt revision and checkpoint corpus across comparisons. Evaluate completion, errors, cost/latency, portability and engineering burden; require held-out decisions and replay. Do not build training datasets or training runs.

**Stage 08 handoff:** Reconcile one `ObservationRef`/`ActionResult` contract, `goal/task/memory` records, authority to issue actions, O1-NAV and player-resource policy, model adapter and checkpoint boundaries. Keep this report provisional until empirical review; do not freeze a specific provider or orchestration dependency prematurely.

## 14. Sources (accessed 3 November 2026)

- **[S1] TypeSafe AI Jev SDK** — https://www.typesafeai.org/tools and https://github.com/jev-ai/typesafe-ai-jev/blob/main/README.md . Typed text/JSON decision interface, not an image model.
- **[S2] TypeSafe official pricing** — https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost . Published price checked 2026-11-03; downstream cost not established.
- **[S3] LangGraph overview** — https://docs.langchain.com/oss/python/langgraph/overview . Persistence, routing and durable execution do not substitute for plan quality or coordinated emulator saves.
- **[S4] PyBoy API** — https://docs.pyboy.dk/api/pyboy.html . Emulator save/load supported; combined Agent checkpoint is a proposed system requirement.
- **[S5] NetworkX path algorithms** — https://networkx.org/documentation/networkx-3.6/reference/algorithms/shortest_paths/index.html . BFS/Dijkstra are established; use standard library for tiny maps if less code.
- **[S6] MLX framework** — https://opensource.apple.com/projects/mlx/ . Plausible local inference path for Apple Silicon, not benchmarked on user's hardware.

**No production changes or empirical evaluation were performed for this stage. This specification is a working research design for collaborative review, not a final technical contract.**
