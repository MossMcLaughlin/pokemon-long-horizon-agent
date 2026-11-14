# Pokémon Blue Agent — Stage 00: Project Charter and Technical-Research Specification

**Version:** 0.1 — review candidate  
**Date:** 2026-11-03  
**Status:** PROPOSED. Requires project-owner approval before being used as the governing baseline for Stage 01.  
**Source:** `pokemon_agent_design_research_spec_v2.md`, especially `00_PROJECT_OVERVIEW.md` and `00_RESEARCH_PROTOCOL.md`, plus the recorded failures and decisions from the previous Pokémon Agent effort.

> **Purpose and boundary.** This is the Stage 00 specification: it defines the product to investigate, required behavior, engineering principles, commissioning and evidence standards, scope of agent autonomy, deliverables and stage gates. It intentionally does **not** freeze module APIs, ROM addresses, model choices, screenshot processing algorithms, timing constants, or code organization. Those belong to Stages 01–08. The result of Stage 09 is an implementation guide, not an authorization to execute it.

## 1. Executive decision record

| ID | Stage 00 decision | Status | Why / implication |
|---|---|---|---|
| CH-01 | Target **Pokémon Blue** in the **PyBoy** emulator, retaining Python as the primary development language. | Baseline; alternative requires evidence and approval | Reuse working platform experience; focus effort on agent engineering rather than emulator engineering. |
| CH-02 | Build a **general, goal-directed autonomous agent**, not a scripted sequence of ROM-specific button presses. | Required product constraint | The agent must make decisions using changing observations, memory, outcomes and plans. |
| CH-03 | **Defeat Brock** is the first substantial gameplay milestone; **Champion victory** is the long-term objective. | Required product scope | Provides an achievable first vertical slice and a clear long-horizon target. |
| CH-04 | Three conceptual product boundaries: **Environment**, **Controller**, **Agent**; a small **Runner** owns execution. | Research starting boundary, not file/process mandate | Prevents mixing observations, button timing and planning as in the prior script. |
| CH-05 | Every agent-requested action must be **bounded** and return a meaningful, evidence-linked **outcome**. | Required behavioral invariant | Prevents silent controller mistakes, infinite waits and misleading 'success' messages. |
| CH-06 | Production gameplay progresses via **Game Boy controls only**; emulator memory may be read if the observation policy permits it but never mutated to cheat progression. | Required gameplay integrity; observation policy open | Distinguishes accessibility to state from permission to change it. |
| CH-07 | Screenshot-only, tile/sprite, read-only state, and **hybrid observation** remain open for comparative research. | Explicitly unresolved | Avoids accidentally optimizing for a vision demonstration rather than reliable agent autonomy. |
| CH-08 | Prefer **one logical planning agent** plus simple deterministic routines before adding model subagents or orchestration frameworks. | Provisional simplicity default | Complexity must be earned by empirical benefit. |
| CH-09 | **One owner** advances emulator state and issues inputs; manual control and agent control are mutually exclusive. | Required safety/coherence invariant | Prevents racing inputs and decisions against stale observations. |
| CH-10 | Prior repository is **evidence and potential salvage**, not a trustworthy implementation baseline. | Required engineering policy | Audit reusable pieces; retain Git, ROMs, saves, config and checkpoints; rebuild core if justified. |
| CH-11 | Stage outputs are **researched domain specifications plus concise owner summaries**. | Workflow requirement | Makes each stage reviewable while preserving technical depth for later integration. |
| CH-12 | Explicit **review gates** separate researched recommendations from frozen decisions. | Workflow requirement | Keeps research agents free to challenge bad assumptions without silently changing scope. |

Only CH-01–CH-06, CH-09–CH-12 represent intended Stage 00 operating boundaries; CH-04 and CH-08 may be refined or superseded by evidence without treating the conceptual goals as dispensable. The project owner may amend any of them through a recorded decision.

## 2. Project mission and what we mean by autonomous

### 2.1 Mission

Create a small, inspectable, cost-conscious system that plays Pokémon Blue from a new game through meaningful goals and ultimately the Champion victory. It observes the world, issues legitimate button actions, understands action results, maintains knowledge and plans over time, reuses learned/reliable skills, and adapts when expectations fail. It should demonstrate practical agent engineering suitable for an ML engineering portfolio.

### 2.2 Distinguish the product from nearby alternatives

- **Autonomous gameplay:** The runtime receives a human-set *goal* and an approved knowledge policy; the agent selects subsequent gameplay actions and recovers without unlogged human game-input or mid-run intervention. A reset or intervention is allowed for development, but must be recorded and disqualifies an uninterrupted evaluation attempt if the evaluation defines one.
- **Scripted baseline/regression:** Human-specified commands or known paths may be used as controller fixtures, never misrepresented as autonomous task planning.
- **Agent with prior knowledge:** The model may possess/generalize Pokémon knowledge; whether externally supplied routes, maps, or online guides are allowed is an explicit Stage 01 policy choice. Prior knowledge must not be falsely described as discovered by exploration.
- **Read-only instrumentation:** Reading emulator state may lower perception cost, depending on the approved policy. It is not the same as modifying party data, map location or story flags to bypass gameplay.
- **Research prototype:** A small isolated experiment may validate an interface, but is not production architecture and must not be presented as a completed gameplay capability.

### 2.3 Product success levels (to be operationalized in Stage 01)

1. **Starter milestone:** From an agreed checkpoint/new game state, navigate the opening interactions and receive a starter through agent-selected actions. Evidence must demonstrate decisions reacting to events, not merely success of a route playback.
2. **Brock milestone:** Obtain a verified first badge/victory against Brock through legitimate play, including navigation, battle, preparation and interruption handling needed along the way.
3. **Game completion:** Reach and confirm the Champion victory under a declared knowledge/observation/intervention policy. Stage 01 will define acceptable completion evidence and retry/reset rules.

These are *outcome definitions*, not claims that any milestone has been achieved.

## 3. Non-negotiable engineering principles

**P-01 — Smallest trustworthy system.** Minimize code, dependencies, moving parts and model invocations; do not optimize away feedback, testability, recoverability or the ability to observe failure. A system that silently presses incorrect inputs is not simpler in practice.

**P-02 — Python first; local-first runtime.** Keep the default application in Python and use PyBoy initially. A secondary language, service or framework requires a documented complexity/reliability benefit. No premature distributed services or orchestration stack.

**P-03 — Explicit ownership.** Separate environmental facts, action execution and strategic choice. Only the Runner controls emulator advancement; the Controller requests bounded input execution through that owner. The Agent never manipulates emulator internals directly.

**P-04 — Closed-loop action feedback.** Every agent action yields its observed outcome or an explicit failure/uncertainty after a finite budget. An action should never be declared completed merely because the requested presses were sent.

**P-05 — Honest state and provenance.** The spec must distinguish observed data, inferred facts, stale cached information and unknown fields, and whether a fact came from pixels, tile/sprite APIs, read-only RAM, supplied knowledge or earlier observations.

**P-06 — No gameplay cheats.** Production actions use Game Boy controls only. No directly setting progression flags, teleporting, patching items, HP or encounters. Emulator mutation may be explored for clearly labeled, isolated testing fixtures only.

**P-07 — Interruptible helpers.** Any higher-level routine must have clear stop conditions, frame/time budgets and return reasons. It must not blindly consume dialogue, choose options, or ignore novel events to meet its intended endpoint.

**P-08 — Coherent state and replay.** Persisted agent memory, plan state and emulator checkpoint must be compatible. Avoid double application of actions after a crash or manual takeover. Specify this contract later; do not assume a framework solves it automatically.

**P-09 — Evidence-based engineering.** Prior failures count as scenarios to reproduce, not as verified diagnosis of the root cause. Future technical claims require official documentation, inspectable code or reproducible measurements.

**P-10 — Reversibility and cost.** Prefer approaches that can be replaced after experiments; monitor latency, model calls and cost *per successful task*, not solely per token or per frame.

## 4. System boundaries to investigate, without prematurely fixing implementation

| Conceptual component | Must own | Must not own | Main research assignment |
|---|---|---|---|
| **Environment / Perception** | Access and presentation of current observations, provenance, confidence/uncertainty, history/caching rules | Strategic goals; direct game mutations; autonomous button decisions | 03 |
| **Controller / Action Execution** | Game Boy input semantics; finite, observable action helpers; outcome reporting and interruption classification | Selecting strategic goals, choosing Pokémon/starter, inventing the meaning of unread text | 04 |
| **Agent / Intelligence** | Goals, plan decomposition, decision policy, task memory, strategy, recovery and selecting actions | Sending raw emulator I/O outside approved controller, changing ROM/RAM as gameplay | 05 |
| **Runner / Runtime** | PyBoy lifecycle, single emulator clock/input ownership, arbitration of manual/agent mode, checkpoint/log integration | Independent strategic planning or hidden gameplay shortcuts | 02 |
| **Gameplay skills** | Reusable navigation, dialogue/menu routines, battle/healing policies where justified | Separate authority to mutate the world or replace strategic planning unobservably | 06 |
| **Evaluation and developer support** | Fixtures, inspection, metrics, regression and progress evidence | Quiet intervention during supposedly autonomous runs | 07 |

These are **responsibility boundaries**, not a requirement for six files, six classes, six agents or six processes. Stage 08 will reconcile precise interfaces after research.

## 5. Scenarios that the research and design MUST explain

| Scenario | Correct system-level requirement | What the previous attempt taught us |
|---|---|---|
| Direction press changes facing only | An action reports actual change; planner/controller may attempt another bounded step | 'Not moved' must not automatically mean fatal failure or endless retry. |
| Downstairs step triggers scene/map transition | Controller returns transition with evidence; agent reobserves and continues | A legitimate warp is not invalid merely because a script expected motion on the old map. |
| Mom's dialogue prints/advances asynchronously | Wait for readable pages, record captured text, detect completion/choices; never claim unseen pages | Fixed A-press counts can exhaust too quickly or skip information. |
| Oak walks to player, speaks, walks, transitions, speaks again | Execution handles alternations of animation/dialogue/transition without assuming one linear type of event | 'Wait until map changes' can deadlock while dialogue needs input; blind A pressing can misfire. |
| Unexpected battle during a route | Suspend navigation, handle or escalate the event, then relocalize/resume | A route is a goal-oriented skill, not an unconditional button tape. |
| Pokémon Center detour | Remember suspended objective, heal using observations, verify result, return to reasonable resume point | A reverse path may be invalid due to ledges, moving NPCs or location changes. |
| Unknown menu, ambiguous text or contradictory observations | Inspect more or safely stop; keep unknown fields unknown | Model confidence/structured JSON cannot substitute for evidence. |
| Manual takeover or program restart | Prevent parallel writers; invalidate stale decisions; align game and memory checkpoints | Durable gameplay requires coordinated external state, not only saved model context. |

**Specific dialogue requirement:** Any dialogue helper's result must disclose pages **actually captured in order**, terminal/interrupt reason, choices if reliably observed, and what remains uncertain. Do not retroactively fabricate text not seen during fast-forward.

**Specific action requirement:** An `attempt step down` near stairs can legitimately end with `facing-only`, `moved`, `transition`, `blocked`, `interrupted`, `timed-out`, or `uncertain`. Exact names and JSON shape are Stage 04 work.

## 6. Research questions and decision ownership

| ID | Decision not yet settled | Why it matters | Research owner / freeze gate |
|---|---|---|---|
| Q-01 | Permitted production observations: screen-only vs tile/sprite/read-only state vs hybrid | Agent identity, reliability, complexity and information integrity | 01 policy + 03 technical evidence; approve before 08 |
| Q-02 | Permitted game knowledge: generic Pokémon facts, explicit maps/walkthroughs, web lookup | What counts as autonomous planning and how performance is evaluated | 01; human approval before 08 |
| Q-03 | Precise button/frame semantics and generic interaction detection | Root of historical failures | 02 + 04, validated via 07 |
| Q-04 | How to read dialogue and choices accurately without missed text | Gameplay decisions depend on information correctness | 03 + 04, validated via 07 |
| Q-05 | How to represent known maps, door transitions and uncertainty | Needed for exploration and revisiting | 03 + 06 |
| Q-06 | Agent model/policy orchestration; when deterministic vs VLM/LLM | Cost, correctness and maintainability | 05, measured via 07 |
| Q-07 | Which state lives in agent memory, observation cache and checkpoints | Continuity, recovery and debugging | 02 + 05 + 07 |
| Q-08 | What to salvage from the old repository | Time and maintenance tradeoff | 02 repo audit; 09 implementation gate |
| Q-09 | What counts as reproducible autonomous success | Prevents confusing scripted fixtures with agent competence | 01 + 07 |
| Q-10 | Which minimum gameplay skills are generic, not hard-coded | First useful autonomous vertical slice | 06, integration in 08 |
| Q-11 | Local vs remote inference; hardware/model/API choices | Speed and cost, possibly observation path | 02 + 05 + 07, never freeze prices without verification |

The presence of an open question is **not** a reason to guess or halt all work. Each question needs an owner, a minimal test or comparison, a fallback and a decision deadline.

## 7. Staged research-to-implementation workflow

### Stage outputs

| Stage | Goal | Full technical/research deliverable | Short owner-facing summary |
|---|---|---|---|
| **00** | Agree project and research governance | This project charter and research specification | Goals, operating constraints, open decisions and review request |
| **01** | Define product requirements and evaluation identity | Requirements specification with IDs, success semantics, knowledge policies, traceability | What qualifies as autonomous and what is in scope |
| **02** | Research runtime and tool stack | Runtime/tooling domain specification, candidate implementation architecture and verification plan | Which tools and why; what needs calibration |
| **03** | Research observation and perception | Environment domain specification, alternative data pathways, uncertainty rules, candidate contracts | What the agent can see and why |
| **04** | Research inputs and action feedback | Controller domain specification, bounded helper semantics, candidate contracts and regressions | How the agent safely acts and learns what happened |
| **05** | Research intelligence and memory | Agent domain specification, model/policy routing, planning and persistence | Where intelligence is used and how costs remain low |
| **06** | Research gameplay capabilities | Skill taxonomy, local algorithms, candidate interfaces and boundary cases | How reusable behaviors achieve game goals |
| **07** | Research evaluation and experiments | Test protocol, experiment designs, metrics, milestone gates | How we know the design works rather than appearing to work |
| **08** | Integrate research and remove conflicts | **Authoritative** master technical specification (including final interfaces or explicit validation-dependent alternatives) | Architectural decisions and residual risks |
| **09** | Translate spec into coding-agent work | Implementation guide, milestone tickets, acceptance evidence and change-control protocol | Development order, oversight and escalation |

**Critical refinement to v2 wording:** At each of Stages 01–07 we deliver a substantial **domain technical specification**, not merely a research essay. It must contain decision-ready candidate contracts, behaviors, integration implications, reproducible evidence and tests. Such contracts are *provisional* until Stage 08 resolves inter-module compatibility and the human approves them. Stage 00 is necessarily the commissioning specification rather than an implementation-level technical design.

### Standard stage workflow

1. **Orient:** Read Stage 00, the target assignment, accepted upstream specs, decision and open-question registers, and relevant recorded project failures. Name inherited decisions and conflicts.
2. **Investigate:** Consult current official documentation/source and, when authorized and feasible, perform limited research-only experiments. Record dates, versions, what was actually tested and limitations.
3. **Evaluate:** Compare the simplest credible baseline with serious alternatives. Analyze cost, code/dependency complexity, reliability, maintenance, reversibility and fit to product goals.
4. **Specify:** Recommend the domain design; state required behavior, component owner, candidate interfaces and data provenance, failure handling, dependencies and measurable acceptance scenarios.
5. **Challenge:** Check historically failed scenarios, unknown events and the cheapest challenger. Test compatibility with upstream approved decisions; propose amendments rather than silently overriding them.
6. **Deliver:** Provide a **full domain specification** as a Markdown artifact and a separately readable **short summary** (core decision, why, what remains open, what needs approval). Add concise decision/open-question register entries.
7. **Review gate:** Accept, amend or reject. Only accepted choices become inherited constraints. Do not force unresolved empirical questions into invented guarantees.

A single lead agent can fulfill researcher/reviewer/coordinator roles in sequence, but must explicitly perform an adversarial review rather than treating its first solution as verified. Parallel subresearch is acceptable within a stage; stage integration is singular.

## 8. Evidence standards, uncertainty and research experiments

Use these labels consistently:

- **DOC-VERIFIED:** Current primary documentation or source code supports the *capability claim*, including URL, version/commit when known and retrieval date. Does **not** imply the specific ROM/setup has been tested.
- **TEST-VERIFIED:** Reproduced in a local/isolated test with inputs, versions, commands, results and relevant artifacts. Do not use for hypothetical tests.
- **HISTORICAL:** Observed/reported in the earlier Pokémon project; not necessarily root-caused or reproducible in the new environment.
- **PROPOSED:** Design judgment, chosen because of explicit criteria; not proof of reliability.
- **UNKNOWN:** Requires evidence; include owner, smallest useful experiment and fallback.

An experiment proposal must identify **hypothesis, environment/preconditions, fixture/inputs, procedure, observed outputs and logging, success/failure interpretation, fallback and owner**. Avoid false precision in thresholds; Stage 07 establishes justified acceptance criteria and sample sizes. Never fabricate benchmark results, API signatures, cost estimates, screenshots or exact text recognized by the system.

Research-only disposable experiments are permissible when explicitly scoped and approved for the assigned stage. They must be isolated from production code and must not delete/change existing repository assets, disclose ROMs/secrets, or silently alter game state in production evaluation. Any repo modification or material spending requires explicit authorization.

## 9. Agent autonomy and escalation contract

Autonomy does not mean blindly executing instructions or rewriting project priorities. Required judgment levels:

| Level | Authority | Examples | Mandatory response |
|---|---|---|---|
| **A — Routine** | Researcher acts independently | Reorder subquestions, add necessary source, improve report structure, prune redundant explanation | Proceed; note important rationale in report. |
| **B — Small, reversible deviation** | Researcher may propose a better local approach and investigate it | Replace a complicated proposed helper with a simpler candidate; adjust nonfinal schema; revise low-stakes test strategy | State original assumption, evidence, change, impact and fallback. Notify integrator. Mark *provisional*, not silently authoritative. |
| **C — Material architecture/policy change** | Researcher may recommend, **cannot approve for project** | Change source-of-truth policy, redefine autonomy/success, replace emulator, introduce parallel agents/orchestration framework, recurring paid services | Present options/tradeoffs and pause the affected design decision for owner approval; continue unrelated research. |
| **D — Destructive, invalid or contradictory instruction** | Stop affected work | Destroy Git/saves/ROM, rely on impossible API, cheat gameplay, fabricate tests, spend without authorization | Do not execute; explain evidence and safe alternatives. Escalate immediately. |

**How to challenge a bad instruction:** Quote/identify the exact assumption, describe the contradictory evidence or failure mode, explain the minimal correction, grade its impact (A–D), identify downstream files/decisions affected, and request approval only when Level C or D requires it. Avoid numerical 'confidence' unsupported by experiments or citations. Documented counterevidence overrides untested certainty.

**No silent substitution:** A better architecture is a proposal until the appropriate review has accepted it; it cannot secretly contradict existing requirements. A reviewer can send work back or require a targeted experiment.

## 10. Design-document consistency and traceability

Maintain two small living registers alongside the specs:

- **DECISIONS.md:** ID, question, adopted/provisional/rejected, options, evidence, rationale, owner, downstream impact, validation gate.
- **OPEN_QUESTIONS.md:** ID, blocker/nonblocker, unknown, experiment/source needed, owner, dependency, deadline, fallback.

Stage-specific findings should cite stable requirement IDs (from Stage 01) and decision IDs; Stage 08 must confirm coverage from **requirement → responsible component → contract/behavior → verification scenario**. No conflicting terminology for observations, results, input ownership or checkpoint state is acceptable at final integration. Stage outputs may carry multiple alternatives only when their resolution criteria are explicit.

Each stage's technical specification should contain, in a practical length: objective and scope; inherited decisions; evidence and alternative comparison; recommended behavior/design; candidate interfaces/ownership/integration; normal example and interruption example; verification plan; risks and fallbacks; decision handoff. Each also needs a concise owner-facing summary. Avoid huge speculative class hierarchies and libraries chosen only for convenience.

## 11. Reuse, revision and implementation authorization

- **Before source edits:** Audit existing repository, test ability to run PyBoy/manual control, and identify salvageable lifecycle, checkpoint and logging code. No need to preserve fragile starter-route logic.
- **Preserve:** `.git`, ROM files, game saves, checkpoints, local configuration, and existing useful debug evidence; do not commit ROMs, secrets or bulky transient artifacts.
- **At milestone boundaries:** Coding agent reads the approved specs and real repository, implements the smallest focused slice, runs agreed tests, reports evidence and limitations, and records any architecture amendment request. Raising timeout constants or adding extra `A` presses is not a substitute for diagnosis.
- **Revisions:** Minor reversible changes can be proposed within scope and accepted by integrator; changes that alter goals, information policy, module authority, recurring costs or project risk need owner review.
- **Authorization:** Completion of Stage 00 does not authorize Stage 09 code execution. The owner approves the Stage 08 master spec and then the Stage 09 implementation guide before production changes begin.

## 12. Research and implementation risk register

| Risk | Why material | Earliest evidence/mitigation |
|---|---|---|
| R-01 Input/frame semantics differ from assumptions | Historic repeated failed steps and transitions | Stage 02/04 calibration on actual ROM/checkpoints |
| R-02 Dialogue pages missed, falsely reconstructed or options auto-selected | Wrong quest decisions without obvious exception | Stage 03/04 capture tests; evidence-linked results |
| R-03 Screenshots alone are unreliable or expensive | Could dominate engineering and token costs | Stage 03 perception comparison including read-only/hybrid alternative |
| R-04 Read-only instrumentation changes project claim | Can make navigation easier without visual perception | Stage 01 explicit information policy and honest evaluation labels |
| R-05 Agent overplans trivial interactions | Latency and cost explode on long horizon | Stage 05 policy cascade, Stage 07 cost per success |
| R-06 Memory drifts from emulator after rewind/crash | Repeated or unsafe actions after recovery | Stage 02/05 coordinated checkpoint design, Stage 07 tests |
| R-07 Hard-coded scripts overfit one game checkpoint | Superficially successful but not agentic | Stage 01 autonomy criteria, Stage 07 varied-start tests |
| R-08 Unneeded framework complexity | Maintenance burden and debugging blind spots | Compare simple Python baseline first, approve additions only on evidence |
| R-09 Full-game ambitions cause overengineering before Brock | Delayed usable vertical slice | Stage 01 milestone boundaries and later-gated capabilities |
| R-10 Old repo reuse carries hidden coupling | Reintroduces failure modes | Stage 02 audit; replace only defective core and preserve assets |

## 13. Acceptance gate for this Stage 00 document

Stage 00 is ready to be **approved for research commissioning** when the owner agrees that:

1. The product goal is an autonomous Pokémon Blue agent, not a fixed script or a screenshot-only benchmark by default.
2. Brock is the first major gameplay milestone and the Champion is the long-term target.
3. Python and PyBoy are sensible starting preferences, not excuses to ignore measured problems.
4. Environment, Controller, Agent and Runner responsibilities are understandable without premature APIs.
5. Observation/knowledge policies are clearly flagged for research and human decision, not quietly frozen.
6. Legitimate gameplay, single-writer execution, bounded feedback and integrity of checkpoints are mandatory.
7. Existing failure cases are required evaluation scenarios.
8. Researchers must produce technical-quality domain specs **and** accessible summaries, each with evidence and explicit unresolved decisions.
9. Agents can challenge and propose small deviations but cannot silently change material constraints, fabricate evidence or perform destructive actions.
10. Stage 08 integrates the authoritative technical spec; Stage 09 produces the approved development guide; production coding remains separately gated.

**Gate result (for owner review):** `PROPOSED / APPROVED / APPROVED WITH AMENDMENTS / RETURN FOR REVISION`.

## 14. Next-stage handoff (to Stage 01)

**Inherit:** This Stage 00 charter, the v2 research protocol, historical failure scenarios, conceptual boundaries, explicit autonomy/legitimacy constraints and stage/report standards.

**Stage 01 must resolve:** The *operational definition* of autonomous success, allowed knowledge/observation alternatives and their evaluation labels; functional/nonfunctional requirement IDs; minimum skill inventory for starter/Brock; first acceptable demonstration and retry/intervention criteria. It must not prematurely select PyBoy API signatures, model vendors, ROM addresses, control frame constants or production interfaces.

**Human decision needed now:** None blocks this review. Approve or amend Stage 00 before inheriting it as project policy. The most consequential unresolved policy—use of structured read-only state—has an owner and research path rather than requiring a guess here.
