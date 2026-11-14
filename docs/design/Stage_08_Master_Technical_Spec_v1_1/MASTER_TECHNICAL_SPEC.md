# Pokémon Blue Autonomous Agent — Master Technical Specification

**Stage:** 08 — Integration and architecture synthesis  
**Version:** 1.1 — owner-directed clarification of Stage 09 implementation/evaluation order — owner review candidate; not yet approved for implementation  
**Date:** 5 November 2026 (v1.1; v1.0 originated 4 November)  
**Authority:** Consolidates the project owner's decisions from Stages 00–07 and the latest stage documents listed in Appendix A. Stage 09 v1.1 supplies the implementation guide and coding-agent handoffs.  
**Evidence:** Technical design has been researched, **not** verified on the owner's current ROM, machine or repository. Example payloads and traces below are synthetic.

> **Single design principle:** Build the smallest reliable system in which one agent can pursue goals in Pokémon Blue, learn from experience, act through Game Boy controls, recover from interruptions, and eventually defeat the Champion. The harness—not model training, general-purpose computer vision or a giant agent framework—is the project.

## 1. Executive specification

### 1.1 Product, milestones and non-goals

The agent controls **Pokémon Blue through PyBoy**. It receives allowed observations of the current game, maintains memory and plans, delegates routine tasks to cheap reusable policies, submits bounded controller operations, and updates its plans from observed outcomes. The intended demonstration is **goal-directed autonomy**, not faithful reproduction of a scripted walkthrough.

**Milestones:** G0 runtime and bounded controls → **G0.5 directed building-to-building autonomous navigation smoke test (engineering gate, not a gameplay objective)** → G1 starter acquired through the autonomous opening sequence → G2 parcel/navigation/wild or rival encounters → G3 Brock defeated and Boulder Badge verified → G4 later prerequisites, puzzles and field moves → G5 Champion defeated. Brock is the first substantial end-to-end objective; the full game is the long-term objective. Do **not** implement all midgame mechanics before the starter slice works.

**Out of scope for the baseline:** training/fine-tuning models or RL policies, LangGraph, multiple independent autonomous agents, a universal Game Boy agent, live walkthrough injection, perfect map coverage, full visual SLAM, full-screen OCR stacks, continuous video capture, production cloud services, and speedrunning. A future vector database is optional experimentation, not part of the baseline.

### 1.2 Binding decisions (approved by owner unless qualified)

| ID | Binding design decision | Why |
|---|---|---|
| M08-01 | One Python application; PyBoy Runner is the **only holder of the emulator and only clock/input executor**. | Prevents race conditions and mismatched observations. |
| M08-02 | Environment, Controller and Agent are separate **logical modules**, not mandatory processes. | Maintains testable ownership with little code. |
| M08-03 | Evaluated gameplay changes the ROM state **only by Game Boy button input**; test-only mutation is isolated. | Honest autonomy and no cheating. |
| M08-04 | Primary information profile **O1-NAV v1.2**: current rendered display evidence, validated currently displayed text/menus/graphics; read-only `(map_id,x,y)`; explicitly requested player party/bag/money projection. | Practical navigation and resource inspection without an omniscient map. |
| M08-05 | **Do not** provide collision maps, precomputed routes, map-to-name databases, warp destinations, hidden flags, opponent hidden stats/moves, RNG or future dialogue. | Agent must discover meanings and routes. |
| M08-06 | **One strategic planning authority**, a deterministic Coordinator, specialized skills/policies and an Agent-owned memory. | High-level reasoning without model calls per step. |
| M08-07 | Models are **finished and swappable**; OpenRouter is the preferred gateway; specialized typed-decision endpoints may require a separate adapter. | A harness-focused project, no training; models differ in competence. |
| M08-08 | Navigation follows current goals; use graph search on **confirmed traversals**, remember interesting unvisited leads, and avoid clearing every frontier. | Efficient exploration and recovery without a walkthrough. |
| M08-09 | Battle is a **separate strategic and tactical Agent capability**, with compact post-encounter memory and an improved next attempt after learning from defeat. | Not merely maximum-damage automation. |
| M08-10 | Task interruption, suspension and resumption are Coordinator responsibilities, with bounded retries and escalation. | Robust long-horizon autonomy. |
| M08-11 | Minimal memory persistence: Python records + JSON snapshot + append-only JSONL log. | Inspectable, restartable and easy to maintain. |
| M08-12 | Reliability and milestone success first; track actions, fainting, inference cost and elapsed time from the beginning; optimize later. | Avoid building an eval platform before a working agent. |
| M08-13 | **Fresh codebase:** create the new implementation independently; do not audit/reuse old application source as an engineering prerequisite. | Owner has chosen to avoid inherited complexity/design drift while preserving existing assets. |
| M08-14 | **Goal separation:** early directed navigation smoke test is separate from normal autonomous gameplay, whose principal supplied objective is to beat the game. Intermediate achievements are Agent-recognized reporting events, not prescribed steps. | Demonstrates agency instead of an implicit scripted walkthrough. |
| M08-15 | **Progress snapshots:** Agent/Coordinator signals milestone candidates from allowed observations; deterministic Runner/evaluator accumulates metrics and commits matching game/Agent/metrics checkpoints. | Reliable counters and savestates, while Agent independently recognizes progress. |

**Baseline knowledge:** `K1` — general Pokémon mechanics and facts, plus knowledge legitimately learned during a run. Prewritten exact route/button scripts are not a valid primary autonomous policy. External guided walkthroughs require separate explicit evaluation labels. `O1-NAV` is a project-specific label; it must not be represented as screen-only or as a PyBoy-provided unified API.

### 1.3 Why the previous approach failed

Historic failures included interpreting downstairs transitions as fatal, prematurely exhausting a fixed dialogue press budget, failing to advance Oak's dialogue during a cutscene, and confusing turning with movement. The new system treats these as **ordinary feedback and interruption cases**. Historical reports are regression requirements, not proof of the old bugs' exact causes.

## 2. Technical evidence and unresolved empirical details

**Documentation-supported:** PyBoy provides button press/release, frame advancement, screenshots, memory reads and emulator save/load; the Pokémon Gen I wrapper exposes resource readers and privileged mutation helpers. The source also documents hardware tile/sprite views, which do not directly identify people, buildings or places. These APIs are supported by current PyBoy documentation (see Appendix B), **not tested on the selected local wheel/ROM**.

**Baseline candidate:** Python via `uv`, PyBoy 2.9.0 for compatibility qualification, standard-library dataclasses/JSON/paths/hashlib/logging, and `pytest` for tests. Pin the working release **after** ROM/OS/controller smoke tests. `Pillow`/NumPy or OpenCV are optional only when proven useful; existing PyBoy image/array output may suffice. A separate agent framework, SQL/vector store, web dashboard or dedicated emulator service is not required.

**Unverified and gated:** ROM byte hash/language and exact memory profile; position reader consistency through fades/warps/battles; currently displayed text decoding; button pulse and inspection timing; menu/naming cursor behavior; SDL window responsiveness while inference is pending; player-resource normalization; battle policy competence; provider latency, structured output and cost. Nothing below asserts those experiments have passed. The exact PyBoy import/API usage, model IDs and availability must be checked again at implementation.

## 3. Canonical architecture and ownership

```text
            [Strategic planner: finished LLM, invoked as needed]
                              | plan/revise
                              v
     [Agent Coordinator: goals, tasks, event routing, escalation]
             |          |         |           |
             |          |         |           +--> [Policy adapters: choose/interpret]
             |          |         +--------------> [Battle policy: tactical/strategic]
             |          +------------------------> [Navigation / interaction / healing]
             v
     [Agent memory: working / spatial / semantic / episodic]
             ^                      |
             |          proposed BOUNDED controller action
             |                      v
          new facts <--- [Controller: mechanics + stop conditions]
                                   |
                              press / tick / release
                                   v
                    [Runner: sole PyBoy owner and clock]
                                   |
                     frozen approved capture (no tick)
                                   v
                     [Environment: typed observations]
                                   |
                    feedback / evidence / current refs
                                   +-----> Controller -> Coordinator

 [Checkpoint/trace] observes boundaries. [Test verifier] is isolated
 from Agent/Controller inputs and may use privileged test-only data.
```

**One decision authority, one writer:** The LLM decides strategic direction; Coordinator selects the active task and callable policy; skills propose actions; Controller checks mechanical preconditions and stops; Runner alone operates PyBoy. A policy cannot independently send inputs, advance frames, mutate RAM or create hidden state via a model tool. Environment may **not** advance the game; a new frame requires an authorized Controller/Runner operation.

**Dependencies:** Data contracts are shared and dependency-light. `runtime` does not import Agent/skills; `environment` interprets immutable Runner-owned captures; `controller` depends on Runner protocol + Environment observations; `skills` depend on public action/observation interfaces and their memory readouts; `agent` coordinates skills/models/memory. Test fixture authority is intentionally not imported by gameplay modules.

### 3.1 Logical module contracts

| Module | Provides | Explicitly excludes |
|---|---|---|
| `runner` | Boot/stop, mode switch, exclusive frame/input execution, immutable capture, epoch, coordinated checkpoint | Planning, semantic locations, arbitrary agent-addressed RAM |
| `environment` | Approved `observe(request)` over a **frozen** capture, visible text/menu/mode hypotheses, nav/resources, events, uncertainty | Buttons, goal selection, learned world graph |
| `controller` | `execute(action)` with deterministic bounded primitives/short helpers, `ActionResult` evidence | Quest strategy, pathfinding, battle decisions, secret source access |
| `agent/coordinator` | Task lifecycle, delegation, progress monitor, event escalation, model decisions | Direct PyBoy API access or autonomous second input writer |
| `memory` | Read/query/update/persist four scopes; evidence-aware facts | Authoritative emulator state or unbounded LLM transcript |
| `skills` | Navigation, interactions, healing/resources, battle; task-scoped next action/status | Raw RAM, unchecked button macros, self-authorized strategic goal changes |
| `models` | Configurable `plan`, `choose`, `interpret` adapters; usage/error reporting | Guaranteed equivalence across models, direct controller side effects |
| `evaluation` | Test fixtures, separate post-run verifier, metric summaries | Verifier findings to live Agent |

## 4. Run identity, authority and the clock

### 4.1 Runtime states

`INITIALIZING → AGENT | MANUAL | TEST_FIXTURE → STOPPING → STOPPED`. Enter `MANUAL_TAKEOVER` as a deliberate authority transition out of AGENT; it cancels new agent dispatch, safely releases held inputs, invalidates old references and marks the episode assisted. A `FAULT` causes a terminal logged stop or checkpoint recovery. Modes cannot implicitly change because an LLM suggests it.

**Emulated time** advances only when Runner performs a positive-frame tick under a bounded command. Network inference, memory lookups and observation processing do not advance emulated time. Real-time duration and emulated frame counts are separately recorded. PyBoy native SDL event processing during frozen model waits is **unverified**; a reliable headless AGENT session plus a separate MANUAL session is the acceptable fallback, not a second uncontrolled ticking thread.

### 4.2 Snapshot freshness and action identity

The canonical immutable reference is:

```python
ObservationRef = {
  "run_id": str, "epoch": int, "observation_id": int, "frame": int
}
```

`epoch` (called `timeline_epoch` in several source documents) is the **canonical timeline invalidation counter** (restore, manual handoff, incompatible state change); `observation_id` changes when Runner creates a new capture/authorized observation boundary. Reinterpreting identical frozen evidence does not imply new game time. Include an immutable `frame_capture_id` or digest for actual image/projection provenance where relevant.

A requested action uses the **current accepted observation ref**. The Runner/Controller must reject a mismatched ref before any input; its response has `termination=rejected`, `reason=stale_ref`, `frames_advanced=0`, `inputs_issued=[]`. No independent model thread can enqueue commands behind the current timeline and later apply them silently. A repeated `action_id` in the same epoch must not execute side effects twice; return the recorded result when safely available, otherwise reject and demand resynchronization. A crash with uncertain execution cannot be solved by idempotency keys alone; restore a coherent committed checkpoint or inspect before any new command.

### 4.3 Manual intervention and evaluation integrity

AGENT mode accepts **only** Controller-originated gameplay input through Runner. Native keyboard input must be gated or the run cannot claim exclusive autonomous control. Manual takeover changes episode classification to MANUAL/ASSISTED, even if control later returns to models. Test-only ROM/wrapper edits are available only to a separate `TEST_FIXTURE` authority and can never be used to accomplish evaluated goals. Distinguish initial playable-start setup from title-screen autonomy.

## 5. Canonical observation and information policy

### 5.1 Allowed information: `O1-NAV-v1.2`

| Group | Available to gameplay | Restrictions |
|---|---|---|
| `display` | Current rendered frame in memory when requested; interpreted currently visible text, menu labels/cursor and mode hypotheses | Screen/tile decoding must be tied to **what was shown**, not upcoming ROM scripts or hidden buffers. No need to save a PNG every action. |
| `navigation` | Current numeric `map_id`, local `x`, local `y` | Three-field, ROM-validated read-only projection; transitional/unknown when incoherent. No map names, collision, full geometry or warp destination table. |
| `party_summary` | Party count, own Pokémon species/nickname/level/current+max HP/status; player-visible moves/PP if validated | Explicit request; no DVs/stat experience/hidden attributes. |
| `bag` | Own item identities/counts | Explicit request; normalize IDs with verified profile; no secret shop inventory. |
| `money` | Own currency balance | Explicit request. |
| `local_scene` | Visible sprite/tile/landmark candidates and observed change cues if implemented | Hardware IDs are not semantic NPC or building labels; no offscreen object lists. |

The **Agent** derives and remembers *which* place a map ID corresponds to, what service a building provides, who an NPC might be, where traversed paths lead, which exits remain merely observed leads, and which dialogue statements are unconfirmed. `K1` general mechanics are allowed as prior knowledge but not as current measured state.

Other RAM, hidden quest/badge/event flags, collision or walkability tables, unfaced NPC movement scripts, full map layouts, opponent exact HP/unseen moves/rosters and RNG are **denied**. Arbitrary RAM addresses and raw PyBoy wrappers never cross the adapter. The external verifier may inspect such data **after** or outside gameplay without feeding it into the policy. Information policies must be immutable for an evaluation episode.

### 5.2 Observation request and result — normative semantic contract

These are the *minimal canonical wire shapes*; dataclasses are sufficient. In-process image bytes may be passed as an immutable frame object/reference instead of JSON serialization. `ObservationRef` is defined above.

```python
ObservationRequest = {
  "expected_ref": ObservationRef | None, # None only for first capture/new epoch
  "groups": list[str],                 # only approved group names
  "include_frame": bool,                # on-demand, normally False
  "compare_to": ObservationRef | None   # same epoch only
}
Observation = {
  "ref": ObservationRef,
  "policy_id": str,                      # O1-NAV-v1.2
  "capture_id": str,
  "display": {"mode": str, "submode": str | None,
              "text": list[dict], "menu_instance": str | None,
              "visible_options": list[str] | None,
              "selected_option": str | None,
              "actionability": "interactive|busy|unknown"},
  "navigation": {"map_id": int | None,"x": int | None,"y": int | None,
                 "status": "current|transitional|unknown|unavailable|stale"} | None,
  "groups": dict,                       # approved resources, with group statuses
  "events": list[dict],                 # evidence-linked observed/derived change cues
  "issues": list[str],
  "evidence": list[str]                 # capture refs, never hidden facts
}
```

**Status rules:** The `display` field may be omitted when that group is not requested; the sample contract shows its fully populated shape. An omitted/unrequested group is `not_requested`, not an empty bag or party. A requested group returns `current`, `partial`, `unknown`, `unavailable`, `stale` or `policy_denied`; include source/profile/capture ref and quality where consumed. Mark facts `observed`, `decoded` or `inferred`. A text page may be `complete`, `partial` or `unreadable`, with captured occurrence ID and gap indicator. `selected_option=null` means *unknown*; it does not mean first choice. `mode` belongs to `{overworld,dialogue,choice,menu,battle,transition,unknown}`; battle and menu submodes distinguish text, animation and actionable menus. `actionability=unknown` is a legitimate state, not a reason for an unbounded wait.

**Coherence:** Runner freezes input during capture and copies any borrowed image buffers before another tick. Do not combine newer RAM values with an older frame under one allegedly current observation. A warp may make `(map_id,x,y)` transitional; no nav policy may treat it as a stable destination until validated. On restore, invalidate temporal screen comparisons, text sessions and caches unless their aligned state was explicitly checkpointed. Retain only event-important frames/pages/choices and error evidence; image capture need not imply a filesystem screenshot.

### 5.3 Dialogue and text

The initial perception candidate is a **small validated currently-displayed-text decoder** (visible glyph/tile region, checked against rendered frame), with on-demand VLM interpretation if necessary. Because the source does **not** prove a universal PyBoy “get current dialogue” string API, the decoder is subject to a concrete prototype gate. Do not read an unprinted dialogue script or infer missing pages from a guide. If a decoder fails, the fallback is **rendered-frame interpretation plus honest uncertainty**, not secret RAM access. The exact choice of tile-vs-pixel decoding is made by the implementation spike based on accuracy and net code burden. Naming screens require their own `menu:naming` context; no automatic A-spamming.

## 6. Canonical controller contract and action rules

### 6.1 ActionRequest and ActionResult

```python
ActionRequest = {
  "action_id": str,
  "expected_ref": ObservationRef,
  "kind": "press|wait|step|advance_one_page|select_visible_option|advance_until_boundary",
  "args": dict,                      # typed per kind; no raw RAM/tool callback
  "preconditions": dict,             # relevant mode, menu instance, position, etc.
  "limits": {"max_frames": int, "max_no_progress_frames": int,
             "max_presses": int | None, "max_pages": int | None},
  "observation_groups": list[str]
}
ActionResult = {
  "action_id": str,
  "termination": "completed|interrupted|no_progress|budget_exhausted|uncertain|rejected|cancelled|emulator_stopped|fault",
  "reason": str,                  # stable reason code, not vague 'failed'
  "before": ObservationRef,
  "after": ObservationRef | None,
  "frames_advanced": int,
  "inputs_issued": list[dict],
  "held_buttons_released": bool | None,
  "outcomes": list[dict],            # evidence-linked events, no invented success
  "text_pages": list[dict],          # observed occurrences; quality and gaps
  "visible_choice": dict | None,     # labels, selected, instance, source
  "issues": list[str],
  "evidence": list[str]
}
```

The kind vocabulary is **capability-gated**, not a requirement to implement all six operations on day one. `press` and `wait` exist first; `step` and `advance_one_page` follow calibration; `select_visible_option` follows cursor validation; `advance_until_boundary` is optional after one-page semantics work. `press` supports all eight controls: `up/down/left/right/a/b/start/select`, with bounded explicit hold and release periods. `wait` advances finite no-button frames. Every action has valid positive limits. Actual frame counts and pulses, not requested counts, are recorded.

**Two axes must never be conflated:** `termination` explains the controller operation; `outcomes` reports observed game changes. A request may stop `interrupted` because `battle_started`, `choice_visible` or `scene_transition`; this is a *correct* return, not a harness crash. `completed` means only the local controller operation finished, **never** healed/defeated Brock/obtained starter. Task/milestone verification belongs elsewhere.

### 6.2 Concrete mechanical semantics

| Action | Required behavior | Stop/return conditions |
|---|---|---|
| `press` | Press one named button, tick held frames, queue/perform release, settle within finite limit; record actual effects. | Invalid ref/mode rejected; cancellation releases, errors qualified. |
| `wait` | Tick no-button frames with finite budget, inspect at relevant intervals. | Significant mode/event/choice interrupt if requested; expiry reports budget, not success by silence. |
| `step(direction)` | Attempt bounded directional progress, comparing valid before/after navigation. A first input may only turn. | `turn_only`, `position_changed`, `scene_transition`, `battle_started`, `no_progress` or `uncertain`; **never assert one tile from input count**. |
| `advance_one_page` | Observe current text, wait for credible readiness, issue **at most a justified** A pulse, inspect result, record page occurrence; A might accelerate printing rather than turn page. | Page changed/closed, choice/menu/battle appeared, uncertainty, no-progress or finite budget. |
| `select_visible_option(label, menu_instance)` | Select only an Agent-chosen label in a **currently validated** menu; verify cursor on target before confirming. | If cursor/label unknown, instance changes, or choice disappears: return `uncertain`/`interrupted` without confirming. |
| `advance_until_boundary` | Optional composition of already tested one-page operations; keep every observed page. | Stop at choice, naming, unknown mode, important transition/battle, capture gap, max pages/frames/presses. |

**No universal readiness bit or arrow rule.** The game can wait for A with no visible arrow; a blinking arrow can disappear between frames. Sampling must use observed temporal evidence and game context. Unknown actionability returns control or requests a *new bounded observation*, not 14 rapid A presses or infinite polling. `tick(n)` can skip intermediate rendered frames, so interactive operations require calibrated short inspection intervals.

**Controller failure ownership:** A blocked tile is not a fatal exception; a map transition is not a failed move; a battle is a normal preemption. Invalid requests and emulator faults are categorically separate. A controller cannot itself choose whether to flee a battle, accept a nickname, buy a potion or switch Pokémon.

## 7. Agent Coordinator, planning and model policy

### 7.1 One logical Agent, multiple callable engines

The Agent consists of a **Strategic Planner** (finished general LLM when needed), a **deterministic Coordinator**, a **policy router**, four memory views and reusable skills. There is only one authoritative active task stack and one accepted action source. Specialists are functions/models consulted under the active Agent's authority, not independently running agents.

Coordinator responsibilities: receive latest observation/result; patch evidence-grounded memory; classify events; maintain task state and parent links; request missing approved information; dispatch an active skill; validate proposed actions; escalate when the current goal is invalid or progress stalls; persist consistent boundaries. Planner is not invoked per tile, per frame, or necessarily after every heal or ordinary wild battle.

**Default escalation order:**

1. Continue a known valid task with local deterministic policy.
2. On uncertain observation or mechanical obstacle, obtain a small new approved observation or a bounded local recovery.
3. On a discrete ambiguous choice, consider a typed-decision model/small LLM if cheaper and adequately validated; otherwise ask the strategic model.
4. On material plan contradiction, repeated nonprogress, important new NPC information, trainer defeat, blackout or new major objective: strategic replanning.
5. On exhausted budgets, policy conflicts, unresolved uncertainty or unsafe input preconditions: honest blocked/failed run, not forced progress.

**Progress monitoring:** Track last confirmed task progress, position/goal changes, repeated `(task, map, position, mode, action)` signatures and retry budgets. A completed healing subtask normally resumes its parent without automatically calling the strategic planner; a blackout or inability to continue may require full replanning. Task-level model decisions have their own bounded wall-clock time and spend limits independent of emulated-frame limits.

**Goal policy (owner-approved clarification):** In the explicitly labeled early smoke episode, it is valid to direct the Agent to leave its starting house and enter another building. The actual main game-playing episode instead receives the broad objective **“Play and beat Pokémon Blue.”** Reporting milestone labels (starter acquired, first battle won, Oak parcel delivered, first Pokémon caught, gym victory) are **not** a prescribed task plan injected into the planner. The Agent chooses and revises intermediate objectives using approved observations, K1 knowledge and memory. It may recognize an achievement that was not the active subtask. Avoid leaking exact quest routes or expected future dialogue through an evaluator-provided hint.

**Milestone recognition vs. verification:** The Agent/Coordinator can propose `MilestoneCandidate(kind, observed_evidence_refs, observation_ref, run/epoch)`, triggered by an observation or successful task. This is **not** a button command and not automatically proof. The runtime deduplicates candidates, records evidence quality and can mark them `confirmed` only if approved observations substantiate the event, or `pending_review` if not. An independent privileged evaluator may later verify a gym/Champion outcome *without feeding facts back to gameplay*. The Agent's request then initiates a safe synchronized metrics/checkpoint write; model prose is not an authoritative counter.

### 7.2 Canonical tasks and skill results

```python
TaskRecord = {
  "task_id": str, "kind": str, "objective": str,
  "parent_id": str | None, "status": "pending|active|suspended|completed|blocked|failed|cancelled",
  "target": dict | None,            # learned place / coordinates / verified UI target
  "preconditions": list[str],
  "completion_evidence": list[str],
  "resume_context": dict,
  "limits": dict,                 # attempts, actions, frames/loop budget
  "last_confirmed_ref": ObservationRef | None
}
SkillOutcome = {
  "task_id": str,
  "status": "progress|completed|interrupted|blocked|uncertain|failed",
  "next_action": ActionRequest | None,
  "observation_request": ObservationRequest | None,
  "memory_patches": list[dict],
  "reason": str,
  "evidence": list[str]
}
```

**Execution rule:** A skill may either propose an action, request an observation, or return a status; it cannot apply emulator inputs. An action or observation is not proof the task completed: Coordinator checks `completion_evidence` against *current permitted observations*. Skill-level `completed` is different from Controller-level `completed` and final milestone verification. For nested interruptions, use a **small parent-linked task stack**, not a general workflow graph: e.g. exploration → healing → wild battle, then unwind to healing and finally exploration if both original goals remain valid. Limit depth/repetitions in configuration and persist the stack with checkpoints.

### 7.3 Validating model decisions

Model roles are `plan(context)`, `choose(candidates, context)` and `interpret(observation/context)`; different finished models implement some or all roles. They return structured proposals and usage, not side effects. The Coordinator validates: response schema, candidate membership, declared source-policy compliance, active task/goal constraints, current observation epoch, legal displayed menu/action, resources and budgets. One malformed-output retry **on frozen context** may be configured; a network retry must not issue the game action twice. A provider outage may route to a declared fallback or cleanly end the attempt. Do not implicitly change evaluation model configuration mid-run without logging it.

**Provider decision:** Prefer OpenRouter as the first gateway for ordinary chat/vision model calls; a separate narrow typed-decision adapter handles Jev-like non-chat APIs where required. Some OpenRouter endpoints support JSON Schema constrained responses, **not all**: check each deployed endpoint rather than relying on the gateway name. No commitment to a specific model ID, pricing or on-device hosting until tested. Provider names live in configuration; task and action contracts do not embed them.

## 8. Memory specification: compact, searchable and correctable

| Scope | Data | Update trigger | Retrieval |
|---|---|---|---|
| **Working** | Goal, active task, task stack, last observations/outcomes, pending choice and budgets | Every accepted action boundary or task decision | Direct current state |
| **Spatial** | Observed traversed directed edges by `(map_id,x,y)`, learned place meanings, door links, goal-relevant unvisited leads, blocked hypotheses | Confirmed movement/transition or evidenced new lead | Position, learned place ID, target, directional clue |
| **Semantic/gameplay** | NPC/building identity hypotheses, services, attributed dialogue/quest claims, general game facts K1 versus actually observed facts, selected important encounter profiles | Meaningful dialogue, interaction, contradiction, important battle | Entity/topic/goal and source |
| **Episodic** | Significant task changes, encounters, failure summaries, observed evidence refs, outcome | Significant event; detailed action history stays JSONL | Recent events, place/goal, previous failure |

Use ordinary Python records and JSON snapshot. A **JSONL evidence/event ledger** is append-only for runs and audits; memory is a compact *derived state* not a copy of every event. Store `source`, `evidence_ref`, `observed_at`/frame and `status` (`observed|inferred|reported|superseded|unknown`) for decision-relevant claims. For an NPC: “NPC said the northern road is blocked” is a **reported claim**, not confirmed objective truth. Later traversal can contradict/supersede it. Uncertainty must not be silently upgraded by model paraphrase.

**Memory update discipline:** Deterministic patches for measured position and resource changes; selective small model/LLM extraction for novel semantic facts or consolidation. Batch or trigger semantic summarization at major events or size thresholds, not every action. Provide a bounded relevant context view to the planner (current goal/task, location summary, latest resources, relevant known exits, recent failures, critical observed dialogue). Do not send all snapshots and all dialogue indefinitely. Record conflicts, preserve original evidence IDs and allow corrections.

**Memory invalidation:** When a battle/heal/item use/purchase occurs, previously cached party/bag facts become stale unless refreshed by a permitted read. A reset/restore invalidates current observation and pending decision refs; persistent memory can be loaded only from a checkpoint on the same game timeline. After blackout or unknown warp, position must be refreshed; do not resume the old route from a presumed coordinate.

## 9. Reusable gameplay skills

### 9.1 Navigation and goal-directed exploration

**World graph:** Nodes are observed `(map_id,x,y)` positions and Agent-created semantic place identifiers; directed edges become confirmed only after **actual successful traversal**, including witnessed map transitions. Never infer the reverse of a ledge/warp by default. A temporary NPC obstruction is not a permanent wall. A route is a sequence of learned graph edges, **not a blind string of buttons**.

**Known destination:** BFS over confirmed edges; a short bounded `step` loop verifies position after each risky segment and stops on battle, dialogue, choice, transition or changed scene. Use weighted routing only if measured risk/cost warrants it. **Unknown destination:** use the strategic goal/direction, visible sign/door/exit leads and learned place relationships to pick goal-aligned frontier candidates. Record unvisited east/north/etc. leads with evidence; do **not** sweep all branches. If a target path is blocked, retry/reobserve locally, retrieve relevant saved leads, then escalate when no credible route remains. Semantic labels (Center, Mart, Oak's Lab, rival) belong in memory and are supported by signs/appearance/interactions, never by a hidden current map-name lookup.

**Re-localize after events:** Read valid current `(map_id,x,y)` under approved profile. A game-supplied numeric coordinate does not itself reveal a route or a building's function. If position is transitional/unavailable, perform bounded waits/visible inspection and stop uncertain if still unresolved.

### 9.2 Interaction, menus, NPCs and healing

Interaction skill approaches an observed object/NPC, uses bounded controls and consumes **only actually observed dialogue pages**. A choice is a new Agent decision; Controller mechanically selects the currently validated option/keyboard character. Repeated text is not globally deduplicated. An unseen future script or arbitrary live walkthrough is not a substitute for page evidence. Naming uses its own explicit keyboard mode (or declare playable-start fixture names if intro is outside the evaluated task).

Healing is a goal-checked skill: choose a **previously discovered** Center or other legitimate option, navigate to it, interact, and verify current party HP/status via approved on-demand projection or current UI; then resume the suspended goal. Shops, items, party switches and moves obey the same rule: a Controller `completed` does not mean the requested item or action took effect. Money and bag changes are observed with fresh reads; no direct state mutation.

### 9.3 Modular strategic battles

Battle is an Agent-owned skill with two separable policy horizons:

- **Encounter strategy** (planner/goal level): Why fight, whether to prepare/train/heal, team/resources to preserve, important known opponent observations, and what counts as success.
- **Turn policy** (replaceable deterministic/typed-decision/small-LLM combination): Choose a single legal fight/move, switch, item, capture or flee action based on current visible battle, own allowed resources, K1 type/Gen I mechanics, objective, and *already observed* opponent information. It does **not** emit raw menu button sequences.

Tactical ranking may consider type effectiveness, accuracy, PP, expected risk, switching cost, status and party survival—not just immediate damage. Exact Gen I damage simulation is optional and must earn maintenance cost. Validate legal actions and actual menu instance before Controller executes. Each turn receives fresh results; no unchecked multitur n battle macro. Important trainer losses generate a compact `EncounterReport` containing actual observed enemy species/levels/moves, meaningful damage/status effects, outcome, uncertain interpretations and possible improvements. Routine wild battles require only resource/progress event logging. The next gym attempt retrieves the prior report and may change preparation or tactic; **model weights never change**. Never provide unseen rosters, exact hidden opponent stats, future moves or RNG.

### 9.4 Interruption / resume rules

- **Battle during navigation:** stop Controller path action → save travel task → create battle child task → resolve → refresh location/resources → resume travel or replan.
- **Healing during exploration:** suspend exploration → navigate/heal child task → verify healing → resume exploration if valid.
- **Battle during healing:** nest battle under healing; unwind in order. A blackout can invalidate the parent route, trigger position/resource refresh and request strategic replanning.
- **NPC quest clue or blocked path:** preserve attributed statement as evidence, update/revise relevant leads and ask planner when it changes strategy.
- **Repeated no progress:** finite inspect/retry budget, then escalate or stop; no unlimited retries and no forced choice on unknown UI.

## 10. Checkpoints, durability, manual controls and logs

### 10.1 Coordinated checkpoint contract

A PyBoy savestate is **not** a complete agent checkpoint. Capture only at a safe action boundary after inputs have been released and no side-effectful helper is half-executed:

```text
checkpoints/<generation>/
  emulator.state          # PyBoy save_state
  agent.json              # task stack, memory, plan and router state
  runtime.json            # ROM hash, PyBoy/Python/config, run/epoch/frame,
                          # policy, model config, last action log offset
  metrics.json            # consistent cumulative counters and milestone-time snapshot
  manifest.json           # schema versions, SHA-256 for files, committed marker
```

For an Agent-triggered milestone, freeze at a **safe action boundary** and snapshot cumulative counters at that same logical boundary, including the Agent's milestone candidate/evidence refs. Write files into a new temporary generation; flush and verify; atomically expose completed generation/manifest last. Never overwrite the only known good checkpoint. Restore validates compatibility/hashes and loads emulator **plus** matching Agent state, increments epoch, invalidates stale observations/outputs and re-captures before permitting inputs. The event log records `checkpoint_committed` or `checkpoint_restored`. If the metric or checkpoint write fails, record failure and retain the last good generation; do not tell the Agent/user a successful savestate exists. Restored timelines must not double-count earlier counters or overwrite previously committed milestone records. If an action crashed at an uncertain boundary, do not reissue its ID on an unknown state; restore a committed checkpoint or inspect and establish a new causal boundary.

### 10.2 Logging and metrics

Run artifacts start minimal:

```text
runs/<run_id>/
  manifest.json        # ROM/config/policy/model/knowledge tier/start type
  events.jsonl         # observation/action/task/model/memory/checkpoint events
  summary.json         # milestone, failure, cumulative metrics, assistance flags
  milestones.jsonl      # Agent-proposed and confirmed events, metric snapshot/checkpoint refs
  evidence/            # selected copied frames/pages/error artifacts
```

Each **action** event records before/after refs, controller termination/reason, observed outcomes, actual pulses/frames and evidence references. Each **model** event records role, backend/model ID, schema/prompt revision, context snapshot ref, response validity, retry/timeout, wall latency and available usage/billing. Each **task** event records goal status, suspension/resumption, relevant memory patches and escalation reason. Log meaningful external API errors, not secrets or raw auth credentials. Retain only decision-critical visual evidence initially; a full video or database is optional.

**Core metrics:** Agent-recognized milestone candidate vs verified milestone (separate); confirmed coordinate transitions vs attempted steps and other presses; Pokémon faint events and party blackouts; model calls/invalid outputs/retries/inference spend; real elapsed time and emulated frames; interruption/recovery/loop counts. Do not create counters by asking an LLM to estimate numbers from history. The Runner/Logger records actions, successful coordinate movements/map transitions, emulated frames and time; event observers update faint/blackout counts; model adapters record usage, latency and costs as reported/estimated/unknown. Milestone-time copies are immutable summaries of those counters. No composite score or expensive eval dashboard required.

### 10.3 Episode labels

`AUTONOMOUS-NEW`, `AUTONOMOUS-CHECKPOINT`, `SCRIPTED/REGRESSION`, `MANUAL/ASSISTED`, `INSTRUMENTED-FIXTURE`, `GUIDED-EXTERNAL`; add observation tier `O1-NAV-v1.2` and knowledge tier `K1`, model configuration and human assistance flag. An automatic coherent crash resume is labeled `resumed`; a human rescue cannot be called uninterrupted autonomous success. Fixture mutation and live guide use remain separately declared. Independent post-run privileged victory verification is allowed but not a gameplay observation.

## 11. Test gates, feasibility spikes and requirement coverage

Stage 07 supplies 26 candidate scenarios (T07-01 through T07-26, including the four owner-directed additions); keep them as a **small prioritized fixture suite**, not 26 mandatory tests before starter acquisition. Owner-approved actions may be implemented incrementally. No exact frame numbers, error percentages, throughput guarantees or paid budgets are fabricated.

| Gate / ID | Earliest engineering gate | Required evidence | Relevant Stage 01 requirements |
|---|---|---|---|
| **GATE-RUNTIME** | Before any agent input | ROM hash and pinned PyBoy, press/release/tick behavior, frozen frame, distinct MANUAL/AGENT, save/load | F01/F02/F05/F09/F18/F19; N02/N06/N07 |
| **GATE-NAVPROFILE** | Before position-dependent `step`/route | Coherent approved `(map_id,x,y)` through turns, steps, warps and restore; unknown during bad transitions | F03/F08/F12; N04 |
| **GATE-DISPLAY** | Before autonomous dialogue choices | Text pages/cursor/context extraction or VLM fallback with safe abstention; Mom/Oak/choice/naming samples | F04/F07/F13; N03/N11 |
| **GATE-CONTROL** | Before `advance_until_boundary` or known-route batches | Bounded primitive/step/one-page handling, proper release, interrupted stairs/battle/choice, no infinite loop | F05/F06/F07/F08/F21; N02 |
| **GATE-CHECKPOINT** | Before long autonomous run/resume | Consistent `emulator.state+agent.json+runtime.json`, stale action rejection, assisted labeling | F18/F19; N06/N07 |
| **GATE-RESOURCE** | Before battle/heal relying on read-only resources | Approved projection matches own UI across battle/heal/purchase; does not leak hidden fields | F03/F15; N04 |
| **GATE-NAV-SMOKE** | **Before** the first integrated starter milestone | From a declared fresh playable game, the Agent with a **directed test goal** leaves the starting house, travels outdoors, and enters a **different building** without a fixed route; actual exterior-to-new-interior observations distinguish it from simply going downstairs | F02/F08/F10/F12; N02/N03 |
| **GATE-STARTER** | First gameplay milestone *during broad game objective* | With principal goal **beat the game**, obtains starter through self-chosen gameplay; Agent recognizes it and triggers metrics + coherent checkpoint with outcome/evidence status | F10/F11/F13/F17/F18 |
| **GATE-MILESTONE-RECORD** | At first milestone report and all later milestones | Candidate deduplication, observed evidence, atomic checkpoint + correct counter snapshot; `pending_review` or checkpoint failure is not silently counted/saved | F17/F18/F19; N03/N06/N07 |
| **GATE-ROUTE-BATTLE** | Before Brock | Goal-aligned leads and learned graph; wild encounter interrupts/resumes; battle policy and resource checks | F12/F14/F15/F16/F20 |
| **GATE-BROCK** | First substantial milestone | True gym victory/badge evidence, ability to learn from important defeat and change next attempt | F14/F15/F17/F21 |
| **GATE-CHAMPION** | Later | Field moves, puzzle handling, prerequisites, final victory evidence with valid run label | F22/F23/F24 |

### 11.1 Full requirement-to-verification mapping

Stage 01 requirements keep their original IDs. The gate table above covers implementation blockers; this register covers **all** functional and operational requirements, including those validated by inspection rather than a separate emulator scenario.

| Requirement IDs | Verification owner and acceptance method |
|---|---|
| **F01–F02** | Runtime/verification: boot declared Pokémon Blue ROM; audit evaluated input trace and deny privileged mutation. |
| **F03–F04** | Environment: provenance, freshness, allowed-mode and unknown handling; T07-06/08/15/21. |
| **F05–F06** | Controller: all eight buttons, release, bounded actions and actual outcomes; T07-01/03/05/19. |
| **F07–F08** | Environment/Controller: capture Mom/Oak text and choices without blind confirmation; distinguish facing-only motion; T07-02/06/07/08. |
| **F09** | Runner: single writer and time source; stale decision rejection; T07-16/17. |
| **F10–F11** | Agent: observe/decide/act/update evidence and correct task/memory state; autonomous starter plus T07-22. |
| **F12–F13** | Navigation/interaction: learned, goal-aligned paths and contextual NPC/menus; T07-04/05/10/11 and parcel milestone. |
| **F14–F16** | Battle/Coordinator: tactical decisions, own resources, suspension/resumption; T07-09/12/13/14/21. |
| **F17** | Milestone verifier: starter party, Boulder Badge, Champion victory, independent from Controller success; GATE-STARTER/BROCK/CHAMPION. |
| **F18–F19** | Runtime/checkpoint: paired restore, invalidated epoch, honest manual/assistance labels; T07-16/17. |
| **F20–F21** | Skills/Coordinator: bounded cheap routines, no-progress recovery/escalation; T07-03/09/11/12/19. |
| **F22–F24** | Later game: item/party/capture, field moves/puzzles and final prerequisites; GATE-CHAMPION with additional fixtures when implemented. |
| **N01, N10, N12** | Architecture/repository review: dependency ledger, single owner per contract, reproducible uv/PyCharm workflow. |
| **N02, N11** | Runtime/controller: finite action/request budgets and explicit fault attribution; T07-01/08/19. |
| **N03–N04** | Evidence/source audit: before/after refs, page and memory provenance; T07-06/15/22. |
| **N05, N08** | Model/eval: usage, retries, billing, cost per successful milestone including failed attempts; T07-20 plus milestone logs. |
| **N06–N07** | Reproduction/asset safety: saved fixtures, manifests, restore tests and safe fresh-repository/asset protection checks; T07-16/18. |
| **N09** | Model/observation trace: selective image/resource requests versus every-frame inference; usage log audit. |

**Essential Stage 07 cases by short code:** T07-01 press/release; 02 facing-only; 03 blocked; 04 corridor/door; 05 stairs; 06 Mom; 07 Oak; 08 yes/no/naming; 09 battle interrupts route; 10 goal-directed north/east lead; 11 blocked northern route; 12 nested heal/battle; 13 defeat→memory→new battle plan; 14 selective battle memory; 15 source-leak canary; 16 save/epoch; 17 takeover/stale model; 18 run identity; 19 model/network failure; 20 provider swap; 21 on-demand player resources; 22 unreliable NPC statement corrected by observation.

**Spikes requiring implementation, not assumed passed:** controller pulse timing and text readiness at varying text speeds; ROM profile for nav/resources; display decoder vs VLM cost/accuracy; SDL/event handling while frozen; recorded route semantic recognition and recovery; model backend structured outputs and latency. Stage 09 must attach each spike to the first feature consuming it, define exact protocol/fixture/pass criteria and fallback, and present material failures for review. No extra observation privileges or direct-state cheating are an automatic fallback.

## 12. Four worked end-to-end traces (illustrative)

### Trace A — Facing-only move (historic regression)

1. Navigation skill wants to move south on a previously confirmed edge; Coordinator approves `step(down)` with current observation ref.
2. Controller validates reference, captures `(map_id,x,y)` before, Runner pulses Down and releases.
3. Environment returns same valid coordinates, a change in facing if genuinely observed, and no confirmed displacement.
4. Controller returns `termination=completed`, `reason=turn_only`, `outcomes=[turn_only]`, frame and pulse evidence. If facing cannot be observed, return `uncertain` rather than asserting a turn.
5. Navigation skill does **not** mark a new graph edge; it may request one more bounded step after a fresh observation. Infinite retries are forbidden.

### Trace B — Going downstairs / changing map

1. Agent's current task is to leave the house. A valid directional press at stairs triggers a fade/new scene.
2. Controller stops as soon as transition evidence is available; returns `termination=interrupted`, `reason=scene_transition`, with old/new refs and `map_changed` if both valid tuples exist.
3. Environment may mark the position `transitional`; Controller then returns partial evidence rather than inventing a destination.
4. Coordinator waits/inspects through authorized bounded operations, obtains current validated position, and patches the learned transition edge with observed endpoints.
5. Agent continues the leave-house goal from the new room rather than crashing on an expected-map assertion.

### Trace C — Mom and Oak mixed motion/dialogue/choice

1. The active objective is to reach Professor Oak and obtain a starter. Movement toward grass is interrupted by visible scripted NPC movement.
2. Controller releases movement and reports `interrupted:scene_motion/dialogue_appeared` as evidenced. Coordinator selects a bounded observation/wait, not a “wait until lab” macro.
3. When dialogue appears, `advance_one_page` records currently displayed text and tests readiness with finite temporal observations. Each A is justified and observed; a pause with no arrow is not necessarily printing.
4. Oak moves again, the mode changes, and later dialogue appears in the lab. The controller never assumes one uninterrupted text session; the task survives this phase switch.
5. At a YES/NO choice or naming menu, action returns before confirmation; Agent/quick policy chooses **a verified visible option**, Controller confirms only with a verified selection/menu instance. Any ambiguous cursor returns uncertain.
6. Acquiring starter is confirmed from observed text and/or a current permitted party read, not the number of A presses. Semantic facts may be saved with source evidence.

### Trace D — Known-route healing detour, interrupted by battle

1. Agent explores toward a northern destination; party HP is stale, so Coordinator requests `party_summary`. Current allowed HP suggests healing.
2. Coordinator suspends the exploration task; creates child `heal_at_known_center`; navigation skill finds BFS route through previously traversed directed edges. It remembers an unrelated east branch as a lead but does not explore it.
3. A wild battle begins while traveling. Controller reports `interrupted:battle_started`; Coordinator suspends healing and delegates an independent battle task with the current goal “survive and preserve resources.”
4. Battle policy uses player-owned resources and displayed enemy facts, chooses legal per-turn actions; Controller executes the battle UI and reports actual outcomes. A routine wild fight adds minimal persistent memory.
5. Battle ends; Coordinator refreshes `navigation` and affected `party_summary` and returns to healing if still sensible. It **does not** resume the old raw button list.
6. The Agent interacts with the nurse, verifies HP/status improvement from current allowed reads; healing skill completes. Coordinator unwinds the parent and rechecks northbound goal and position.
7. If the party blacked out instead, route and assumptions are invalidated and planner receives a short failure context; after important gym defeat, learned opponent facts are summarized and guide a new preparation plan.

## 13. Contradictions resolved and decisions reconciled

| Integration conflict | Master resolution | Status |
|---|---|---|
| Previous Stage 09 M00 legacy audit vs owner fresh start | Create an independent new project; no legacy reuse/audit prerequisite, while preserving existing assets and lessons as test cases. | Owner decision, settled |
| Previous Stage 09 starter-first agent milestone vs navigation-first validation | M05 directed building-to-building smoke test, then main game-completion goal with passive starter/battle/parcel/capture progress events. | Owner decision, settled |
| Agent detects milestones vs reliable metrics/checkpoint saving | Agent/Coordinator requests milestone report; deterministic runtime records counters and commits coherent snapshot; verifier may confirm later without gameplay leakage. | Contract, settled |
| Stage 01/earlier Stage 03 screen-only vs hybrid preference | Approved **O1-NAV-v1.2** for primary run; screen-only O0 is an optional separately labeled comparison. | Owner decision, settled |
| Stage 03 v1.1 navigation-only vs Stage 06 resource approval | Stage 03 **v1.2** combines read-only map/X/Y **and** explicitly requested own party/bag/money. No other access. | Owner decision, settled |
| Environment may request later frames vs Runner owns clock | Environment interprets frozen captures; only Controller→Runner may wait/tick. | Contract, settled |
| Stage 04 result `completed` vs Stage 06 skill/milestone `completed` | Three independent levels: **Controller local operation**, **Skill task evidence**, **milestone verifier**. | Contract, settled |
| Stage 05 single suspended task vs Stage 06 nested interruptions | Minimal **parent-linked task stack** with bounded nesting, one active leaf. | Owner-endorsed refinement, settled |
| Frontier exploration vs goal-directed travel | Goal-aligned leads and learned routes, unrelated branches recorded rather than systematically visited. | Owner decision, settled |
| Battle deterministic baseline vs strategic battle requirement | Modular encounter planner and per-turn tactical policy; post-loss memory and adaptive preparation; no training. | Owner decision, settled |
| Jev for routine controller actions vs deterministic Controller | Use deterministic Controller mechanics; typed models for ambiguous bounded **Agent decisions**. | Clarified/settled |
| LangGraph and multiple agents vs simple Python loop | No LangGraph initially; one agent/coordinator, model adapters and skills. | Owner decision, settled |
| PyBoy wrappers include read and mutate methods | Narrow allowlisted Runner adapter; raw wrapper never reaches Agent/Controller. | Design, settled; reader verification pending |
| PyBoy screen buffers reused across ticks | Copy persistent evidence and pair with same-frame state; no stale-buffer claims. | Design, settled; test pending |
| Display text assumed directly exposed as string | Validate narrow displayed-only decoder; otherwise VLM/current-frame fallback; never access future text or synthesize missing pages. | Research uncertainty with implementation gate |
| Timing/SDL/model support assumed from docs | Explicit spikes and pinned version tests; no invented guarantees. | Implementation-gated, not a spec conflict |

## 14. Open experiment and decision register

| ID | Experiment / owner (Stage 09 assignment) | Decision rule and fallback | Affected modules |
|---|---|---|---|
| X08-01 | ROM/PyBoy compatibility & button edge timing — runtime/controller engineer | If 2.9.0 fails reproducibly, pin a verified alternative; preserve explicit release / truthful outcomes. | runner, controller |
| X08-02 | `wCurMap`/X/Y source profile and transition coherence — environment engineer | If profile unverified, `navigation=unavailable`; validate revised reader, otherwise owner-review policy/visual fallback before promising route skills. | environment, navigation |
| X08-03 | Party/bag/money read and visible-value normalization — environment engineer | Disable wrong fields, return unknown or inspect menus; never broaden read privileges. | environment, battle/heal |
| X08-04 | Currently displayed text, blink/no-arrow readiness and capture gaps — environment+controller engineers | Adopt smallest passing decoder; use VLM or conservative page-level manual-capable primitive, stop uncertain rather than skip choices. | perception, controller |
| X08-05 | Manual SDL/window close while model waits — runtime engineer | Headless AGENT + separate manual session if hot native UI takeover fails; no concurrent clock. | runner, CLI |
| X08-06 | OpenRouter chat structured outputs and Jev typed adapter — model/agent engineer | Validate each endpoint/model; schema-reject malformed responses, single retry on frozen input or declared fallback. | models, agent |
| X08-07 | Goal-directed learned navigation and semantic NPC/place identification — skills/agent engineer | If mistaken landmarks/blocked paths, qualify leads, inspect current scene and replan; not hidden world map. | memory, skills |
| X08-08 | Strategic battle efficacy and encounter learning — battle/agent engineer | Start legal safe turn policy; inspect trainer loss, store compact report, require changed evidence-informed next strategy. | battle, memory |
| X08-09 | Checkpoint/epoch crash recovery — runtime/agent engineer | Resume only from verified matching complete generation; otherwise abort cleanly and declare new attempt. | runner, agent, log |
| X08-10 | Model/cost/latency comparisons — evaluation engineer | Do after baseline success; prefer simpler equal-performing engine; record failures as well as successes. | models, evaluation |

**Decision authority:** Small reversible local changes may be explored and documented by an engineer. Changing O1-NAV data permissions, milestone/autonomy semantics, emulator framework, model-training ban, paid spend limit, or adopting a major orchestration service is **material** and requires owner approval. Destructive file changes, fabricated evidence and privilege leakage are stop conditions. No new owner question blocks Stage 09 planning; **no implementation validation may be marked passed** until an engineer runs the named test.

## 15. Minimum repository layout and Stage 09 handoff

The following is a **small suggested structure**, not a requirement for one file per class. Start in a **new isolated project/repository** as expressly requested by the owner. Do not audit/refactor/import old source code as a prerequisite. Preserve the legacy `.git`, ROMs, saves, checkpoints and local settings untouched; reference owned ROM bytes through ignored local configuration.

```text
pokemon-agent/
  pyproject.toml                  # uv-managed, pinned dependencies
  src/pokemon_agent/
    runner.py                     # exclusive PyBoy, clock, captures, mode
    environment.py                # source allowlist + observation projection
    controller.py                 # bounded actions & actual outcomes
    agent.py                      # coordinator, planning and policy dispatch
    memory.py                     # four scopes + persistence helpers
    skills.py                     # small navigation/interaction/battle skills initially
    models.py                     # chat/typed-decision adapters
    contracts.py                  # dataclasses/enums, validation, versions
    checkpoint.py                 # coordinated save/restore
    cli.py                        # run/manual/inspect/replay commands
  tests/                           # pytest, ROM-free unit + local fixture integration
  docs/MASTER_TECHNICAL_SPEC.md    # approved Stage 08 after owner review
  .gitignore                       # ROMs, saves, run traces, secrets, bulky fixtures
```

No SQLite/vector database, LangGraph, multi-agent platform, custom web GUI, model training infrastructure or many-layer plugin registry. Keep skill implementations in one file until separate battle/navigation modules materially help readability. Use `dataclasses` or simple validated dictionaries, not both a heavy schema framework and custom duplicate validation. Tools must be replaceable by narrow documented interfaces, especially battle policy/model backends.

**Stage 09 must produce:** a sequenced development guide with bounded, Codex-ready tasks; each task names upstream contract/requirements, expected files, acceptance fixture and evidence, explicit stop conditions, status report, model/ROM cost impact and permitted engineering deviations. Build in working vertical slices: clean bootstrap → runtime smoke → position/display probes → controller regressions → minimal Agent/navigation → building-to-building autonomous smoke test → broad gameplay with milestone recognition → battle/parcel/capture → Brock → Champion. Track exact ROM hash/PyBoy wheel and versioned source profiles, and run selective tests at each milestone, not the full game on each edit.


### Owner-directed implementation sequencing (v1.1)

Stage 09 M00 is now a **new-project bootstrap**, not a read-only legacy audit. Basic navigation and goal interpretation must exist by M04; a directed M05 test must traverse **house → outdoor scene → different building** before starter gameplay is used as an autonomy milestone. From M06 onward, evaluated main gameplay is instructed only to beat the game; first starter, first winning battle, parcel delivery, first catch, Brock and later achievements are **monitored Agent-recognized events**, not step-by-step instructions. The Stage 07 v1.1 tests `T07-23..26` apply. This amendment does not change O1-NAV or any Controller source permissions.

## Appendix A — Exact integrated source documents and precedence

1. `STAGE_00_PROJECT_CHARTER_AND_RESEARCH_SPEC.md` (Stage 00 v0.1; accepted as working charter).
2. `STAGE_01_REQUIREMENTS_AND_AUTONOMY_SPEC.md` (Stage 01 v0.1; **provisionally accepted** with K1).
3. `STAGE_02_RUNTIME_AND_TOOLS_SPEC.md` (Stage 02 v0.1; **provisionally accepted** runtime direction).
4. `STAGE_03_ENVIRONMENT_AND_PERCEPTION_SPEC.md` (**Stage 03 v1.2**, merged navigation and player-resource approvals; supersedes v1.1 and separate amendment).
5. `STAGE_04_CONTROLLER_AND_FEEDBACK_SPEC.md` (Stage 04 v1; provisionally accepted).
6. `STAGE_05_AGENT_PLANNING_AND_MEMORY_SPEC.md` (**Stage 05 v0.2**) **plus owner's subsequent architecture clarifications** (deterministic Coordinator, planner escalation, OpenRouter preference, no LangGraph; recorded in Stage 06 accepted handoff).
7. `STAGE_06_GAMEPLAY_CAPABILITIES_AND_SKILLS_SPEC.md` (**Stage 06 v1.1**, goal-directed exploration, selective encounter memory and resource access).
8. `STAGE_07_EVALUATION_AND_FEASIBILITY_SPEC.md` (Stage 07 v1; provisionally accepted).
9. `00_RESEARCH_PROTOCOL.md` and `08_TECHNICAL_SPEC_SYNTHESIS.prompt.md` (commissioning and review rules).

**Precedence:** explicit latest owner approvals in conversation > latest revised stage document > earlier provisional stage recommendation > external examples. This master spec resolves conflicts but **does not erase** the original research or claim it was experimentally executed. If the owner approves Stage 08, this file becomes the engineering system-of-record; research documents remain supporting evidence.

## Appendix B — Primary reference starting points

- PyBoy API (frame, buttons, save/load): https://docs.pyboy.dk/api/pyboy.html
- PyBoy Pokémon Gen I wrapper: https://docs.pyboy.dk/plugins/game_wrapper_pokemon_gen1.html
- PyBoy wrapper implementation and resource readers: https://docs.pyboy.dk/_modules/pyboy/plugins/game_wrapper_pokemon_gen1.html
- PyBoy tiles/sprites and screen buffer: https://docs.pyboy.dk/api/tilemap.html ; https://docs.pyboy.dk/api/sprite.html ; https://docs.pyboy.dk/api/screen.html
- Red/Blue reverse-engineered text and RAM symbols (verify exact build/tag): https://github.com/pret/pokered/blob/master/home/text.asm ; https://github.com/pret/pokered/blob/master/ram/wram.asm
- OpenRouter structured outputs (per-endpoint support differs): https://openrouter.ai/docs/features/structured-outputs
- Jev / TypeSafe model family: https://docs.typesafe.ai/models
- LangGraph documentation (background comparison only; **not selected**): https://docs.langchain.com/oss/python/langgraph/overview

**Review acceptance condition:** A future engineer can trace each controller action from current evidence and task decision through the sole Runner to a truthful outcome; data permissions are enforceable; task/memory/checkpoint timelines agree; hard historical regressions have tests; remaining uncertainties have bounded experiments, accountable owners and safe fallbacks. Owner acceptance is required before this becomes a frozen implementation authority.
