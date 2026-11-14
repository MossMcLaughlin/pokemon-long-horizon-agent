# Pokémon Blue Agent — Stage 09 Implementation Guide and Coding-Agent Workflow

**Version:** 1.1 — revised owner-directed review candidate, 5 November 2026  
**Status:** Planning deliverable only. **No production implementation is authorized or claimed.**  
**System of record:** `MASTER_TECHNICAL_SPEC.md` (Stage 08 v1.1, including owner-directed implementation/evaluation amendments; pending final human sign-off).  
**Upstream:** Stage 00 charter/research protocol, Stage 01 requirements, Stage 02 runtime, Stage 03 **v1.2**, Stage 04 controller, Stage 05 v0.2 plus owner clarifications, Stage 06 **v1.1**, and Stage 07 evaluation.  
**Purpose:** Enable Codex (or an equivalent coding engineer) to implement one bounded, independently verifiable milestone at a time without reproducing the previous project's complexity and failure patterns.

> **Implementation principle:** Start with a clean codebase; deliver the smallest functioning vertical slice; observe exactly what happened. Implement the **general agent**, not a hidden walkthrough. The first directed test is a simple navigation smoke test; thereafter the gameplay objective is to **beat Pokémon Blue**, with intermediate accomplishments recognized and reported rather than supplied as planner goals. Challenge wrong instructions with evidence instead of extending brittle scripts.

## 1. Binding product and engineering constraints

These are inherited decisions, **not implementation options for Codex to silently reconsider**.

1. **One Python application** with a sole PyBoy `Runner` owning inputs, frame advancement, and frozen snapshots. Environment, Controller, Agent, memory, models, and skills are logical modules, not mandatory services.
2. **Gameplay state changes only via Game Boy buttons.** Special test-only manipulation must live behind isolated fixture authority and may never feed evaluated gameplay.
3. **Observation policy `O1-NAV-v1.2`:** current displayed evidence; validated currently displayed text, menus, and graphics; current read-only **numeric map ID / player X / player Y**; and explicitly requested read-only, filtered own **party / bag / money**. The source policy is immutable per episode.
4. **No privileged world information** in live gameplay: no collision tables, map geometry, warp destinations, automatic map names/building identity, unseen dialogue, hidden quest flags, future battle data, hidden enemy statistics, or RNG. A numeric map ID is a location key, **not** a semantic label.
5. **One strategic planning authority + deterministic Coordinator.** Skills and pretrained model policies propose actions; Controller validates and executes bounded mechanics; Runner is the only button writer. No LangGraph or independent input-writing agents.
6. **Models are finished/swappable; no training or fine-tuning.** OpenRouter is the preferred model gateway, with a separate typed-decision adapter if needed for Jev. Models cannot bypass observations, validation, or budgets.
7. **Navigation learns real traversals and follows goals.** Record unvisited directional leads without exhaustive frontier sweeping. An NPC's statement is an attributed claim, not immediately proven truth.
8. **Battles are strategic and modular.** Encounter preparation, per-turn tactics, and concise post-encounter learning are separate. Important trainer losses can inform a different later plan. Routine wild battles should not create large permanent memories.
9. **Four memory views:** working, spatial, semantic/gameplay, episodic. Ordinary Python records + JSON snapshot + JSONL evidence log before more elaborate stores.
10. **Uncertainty is explicit.** A Controller `completed` does not prove a task completed; a task `completed` does not prove a milestone. All three levels have separate evidence.
11. **Reliability/progression first; optimization later.** Runtime code maintains counters continuously (confirmed movements, attempted controls, emulator frames, wall time, faint events/blackouts, model usage and estimated/reported cost, recovery). Agent recognizes significant milestones and requests reporting; the Runner persists a metric snapshot and coherent checkpoint at that safe boundary.
12. **Clean start is a binding owner decision.** Do not import or refactor the old project's architecture or scripts. Treat the earlier failure history as regression knowledge only. Preserve any existing ROMs, user saves, historical repos and private configuration; reference the locally owned ROM from the new project without distributing it.
13. **Goal separation:** A specifically labeled autonomous smoke test may explicitly ask the Agent to leave the starting house and enter a different building. Main gameplay runs receive the broad goal to beat the game, NOT a scripted list of mandatory subgoals. Starter, first successful battle, Oak's parcel delivery, first capture and gym victory are milestone events for reporting and verification, not hidden action recipes.

**Knowledge policy:** `K1` general Pokémon mechanics permitted; no supplied step-by-step button walkthrough as the Agent's primary policy. Label any external guided run. An autonomous checkpoint episode is not a fresh-start full-game result.

## 2. Authority, design-change control, and the source of truth

**Authority order:** latest explicit owner decision → approved Stage 08 master → latest owner-approved stage amendments → active approved milestone → engineer's local judgment. If a source document disagrees with a newer owner decision, record the discrepancy and follow the owner decision; propose a master correction rather than quietly maintaining two contracts. Stage 08 is **provisional until explicitly accepted**; approval to *write* Stage 09 is not permission to edit production files.

**Decision ownership:** The owner signs off on architecture/information policy and milestone transitions. The engineering lead/Codex chooses low-risk code structure and test details within an authorized task. Codex's own reasoning is not independent evidence that a material change is correct.

### Four levels of engineering autonomy

| Level | Engineer/Codex authority | Required behavior and evidence |
|---|---|---|
| **A — Routine** | Select helper function names, use a small equivalent standard-library implementation, narrow test setup, reorder internal subtasks within approved scope | Implement, test, report briefly. No approval cycle per line. |
| **B — Small, reversible correction** | Correct a local bug, adjust a non-public helper, narrow a too-broad assertion, change a pulse candidate **based on observed tests** without changing accepted semantics | Record original hypothesis, actual evidence, diff, affected tests, and fallback. Can proceed only if interface, data policy, budget, and acceptance gate remain unchanged. |
| **C — Material decision** | Broaden observations, change agreed contracts or success criteria, add a framework/service, change emulator architecture, alter approved spend or large dependencies, rewrite milestone gate, replace the accepted stack | **Stop the affected work and request owner approval** with two options, impact, and minimal verification plan. Continue unrelated safe work if useful. |
| **D — Destructive, unauthorized or internally contradictory** | Delete/rewrite ROMs/saves/`.git`, expose secrets, mutate live game state, hide failed verification, fabricate evidence, use unbounded calls/actions | Do not execute. Protect files, report the blocker, provide safe alternatives. |

**Additional guardrails:** Do not create a Git branch, reset/clean the worktree, commit, push, install global software, move secrets, change remote settings, or delete legacy files unless authorized. The owner has explicitly chosen a **new implementation from scratch**. Do not propose reuse of legacy source as the default, do not read it to derive the new runtime, and do not copy legacy scripted routes. Separate the new Git history from the legacy repository; preserve the legacy repository and user-owned ROM/save/checkpoint/config assets without deleting or overwriting them. Minimal inspection of the selected ROM path, local Python/PyBoy availability and asset safety is allowed for the fresh bootstrap.

### Spec-error procedure

When an assumption appears wrong: (1) isolate the earliest divergence with a replay/fixture, (2) identify whether the bug is in PyBoy, observation, controller, skills, or plan, (3) compare the smallest valid alternatives, (4) classify A/B/C/D, (5) present proposed change and affected contract/test/decision IDs, (6) implement only after the necessary gate, (7) update the canonical doc and add a regression test. **Never** respond to Oak/Mom dialogue failures merely by adding more `A` presses or increasing deadlines.

## 3. Clean-project bootstrap (M00; supersedes repository audit)

**Binding owner decision:** start implementation from scratch. No reuse/refactoring audit of the old codebase, no migration plan, and no permission to modify the old repository. Historical Mom/Oak/stairs failures remain *test scenarios*, not code templates.

M00 creates or identifies the **new project root** and its new Git repository (only once explicitly authorized for implementation), establishes local environment facts, and prepares a safe asset/config plan. It should not run or change the legacy application.

**M00 minimum checks and deliverables:**

1. Confirm the new project root and `git status` (initialize a new repository only with owner authorization), Python and `uv` availability, OS, candidate PyBoy version and a minimal dependency strategy. Do not create branches automatically.
2. Locate the user-provided legally owned Pokémon Blue ROM without copying it into source control, hashing it or displaying its bytes only as needed. Use a path in local ignored configuration; never commit the ROM, secrets, `.sav` or state files.
3. Establish an independent `runs/` and `checkpoints/` output path; do not overwrite or mutate existing legacy saves. If starting from a copied save, explicitly label the episode as checkpoint-based rather than new game.
4. Establish a small `.gitignore`, packaging/test command proposal, and named evidence/test gates. No need to map or run the old source tree.
5. Produce `BOOTSTRAP_REPORT.md`: new path and Git state, selected runtime/tooling candidates, ROM hash/provenance status, asset-protection confirmation, initial proposed file structure, unknowns and M01 authorization needs.

**M00 exit:** an owner-approved, clean location and reproducible setup plan ready for M01. M00 does not prove the emulator works and does not authorize paid models. If the new directory is absent, owner authorization for creating it must precede modification. Avoid `git clean`, `git reset --hard`, automatic migration and any destruction of the old project.

## 4. Minimal technical layout and persistent handoff files

Stage 08's proposed paths are **targets for a fresh project**, not guaranteed filenames:

```text
pokemon-agent/
  README.md                     # project commands, setup, current status
  AGENTS.md                     # short durable coding rules (only if needed)
  pyproject.toml / uv.lock      # created as dependencies are selected
  src/pokemon_agent/
    runner.py environment.py controller.py contracts.py
    agent.py memory.py skills.py models.py checkpoint.py cli.py
  tests/                       # pure tests; local ROM tests opt-in
  docs/
    MASTER_TECHNICAL_SPEC.md
    DECISIONS.md               # accepted changes + pending approvals
    CURRENT_MILESTONE.md       # one current handoff, not history stack
    VERIFICATION.md            # observed test evidence and open checks
  runs/                        # local ignored manifests/JSONL/evidence
  checkpoints/                 # ignored coordinated game+Agent checkpoint generations
```

**Do not introduce all modules before needed.** Keep code in one simple file when it is clearer; split `skills.py` later when battle/navigation implementations really require independent maintenance. Avoid redundant code-generation scaffolding, database servers, orchestration frameworks, hidden background workers, dashboards, or universal plugin registries. `AGENTS.md` should contain a handful of durable project-specific invariants (no hidden RAM, single writer, one milestone, safe asset preservation), not the entire design specification.

**Local artifact policy:** ROMs, savestates, large traces, secrets, and experimental media stay local/ignored unless the owner explicitly chooses otherwise. Safe test manifests, synthetic fixtures, scripts and small metadata can be committed once authorized. Never treat `.gitignore` as proof a tracked sensitive file is absent; inspect tracked files first.

### Fresh Codex session bootstrap

The first message in a new coding session should direct it to read, in order: **(1)** `AGENTS.md`/`README.md` if they exist; **(2)** `MASTER_TECHNICAL_SPEC.md` and accepted decision log; **(3)** `CURRENT_MILESTONE.md` / handoff; **(4)** `VERIFICATION.md`; **(5)** `git status`, relevant source and tests. It then summarizes the current allowed scope, uncertain assumptions, proposed tests, and blockers **before edits**. No dependence on previous chat memory. Avoid building several redundant full-length handoffs in Git; one active handoff plus compact history in the decision/verification registers suffices.

## 5. Milestone dependency plan

**Implementation order is a dependency plan, not a game walkthrough.** The first autonomous test proves minimal navigation before requiring a starter. Later accomplishments are recognized during runs where the strategic instruction is only **“Play and beat Pokémon Blue.”** The Agent may naturally adopt starter/parcel/capture objectives based on its own observations and general K1 knowledge; a milestone list in the reporting layer must not be copied into the planner as a forced route or action list.

| Milestone | Bounded engineering deliverable | Exit evidence and honest limitation |
|---|---|---|
| **M00 Clean bootstrap** | Fresh Python/uv project; isolated Git history; ROM/config/saves protected; no legacy code audit/reuse | `BOOTSTRAP_REPORT.md`, local environment facts, approved M01 scope; no emulator success claim |
| **M01 Emulator shell** | Sole PyBoy Runner, manual mode, finite press/wait/release, frozen frames and emulator-only save probe | Real-ROM button/clock/release evidence, T07-01, restore probe |
| **M02 Environment** | O1-NAV approved allowlist, current map/X/Y, on-demand own party/bag/money; displayed-text/menu extraction experiment | Coherence/source-denial tests and labeled uncertainties; no unapproved hidden map data |
| **M03 Controller** | `step`, `advance_one_page`, choice/keyboard mechanics, interruption outcomes, stable Mom/Oak/stairs handling | Real bounded interaction tests; no blind presses/hidden scripted route |
| **M04 Minimal autonomous harness** | One Planner + deterministic Coordinator, short memory and task state, swappable model adapters, basic goal-oriented navigation/interaction, coordinated Agent checkpoints, cumulative counters and milestone-report API | Model response validation; task interruption and stale-reply tests; supported limited end-to-end agent loop |
| **M05 First autonomous navigation smoke test** | From a declared fresh playable new-game state, **exit the starting house, reach outdoors, and enter a different building**. Explicit directed test goal is allowed here only. | `GATE-NAV-SMOKE`: location/transition evidence and full autonomous trace; no prewritten button route, no hidden building label; no starter or combat prerequisite |
| **M06 Continuous-game baseline and starter recognition** | Start autonomous gameplay from a declared new-game state with sole broad goal to beat the game; Agent autonomously plans opening gameplay and **reports** starter acquisition when observed | `GATE-STARTER` is event-based, not a planner instruction. First integrated `milestone → metrics snapshot → coherent checkpoint` proof. Save/restart identity verified |
| **M07 Early combat and quest progression** | Modular basic strategic/tactical battle, dialogue/NPC interaction, learned locations and selective memory; continue broadly goal-directed play | Agent reports **first battle victory** and **Oak parcel delivery** when they actually occur; may be different order; explicit losses/unfinished states remain visible |
| **M08 Capture, resources and interruption recovery** | Capture mechanics, healing/items, party checks, nested interrupts and goal-directed alternate routes | Agent reports **first Pokémon capture** when achieved; resume after wild encounter/side task; save real metric/checkpoint records |
| **M09 Brock / strategic battle improvement** | Important encounter strategy, post-loss memory and adjustment, learned-route travel and first gym progress | `GATE-BROCK`: observed/verified Boulder Badge and failure/retry evidence; no hidden opponent roster |
| **M10 Later-game to Champion** | Extend field moves, puzzles, party choices and game-specific skills only as needed; full-game completion | `GATE-CHAMPION`: evidenced final win from accurately labeled fresh/checkpoint/assisted episode; full run metrics |

**Important:** M05 is a directed *capability test* and does not count as a successful full-game autonomous run. After M05, milestones are **passive progress observations**, not execution stage instructions or preloaded plans. Features may require independent short fixtures and separate test episodes as built. Do not falsely call a series of separately restored checkpoint tests one uninterrupted run. A genuine fresh-start completion must be recorded as its own uninterrupted or explicitly crash-resumed episode, including model/software configuration changes.

**Milestone reporting protocol:** At meaningful observations, the Agent/Coordinator may submit `MilestoneCandidate(kind, evidence_refs, observation_ref)`. The Runner/evaluator records it as an **agent-recognized candidate**, deduplicates it by run/timeline/event identity, captures the latest cumulative counters, and requests a coordinated `emulator + Agent memory + runtime + metrics` save only at a safe action boundary. Accepted evidence can mark it `confirmed` using approved observations, or `pending_review`; independent privileged verification can run afterward but cannot inform gameplay. Model assertions alone never create a confirmed milestone. If checkpoint fails, log `checkpoint_failed` and preserve the last valid generation; do not announce a successfully saved checkpoint. The Agent requests the report; reliable code performs the accounting/write.

**Core counters:** start/finish wall time including inference waits; emulator frames; attempted controller actions and button presses; confirmed coordinate movement plus transitions (separate); Pokémon faint events and team blackouts; model calls, tokens if returned, expense (`reported/estimated/unknown`); planner escalations/recovery and milestone count. Counters are monotonic per timeline and never blindly added across restored branches. Preserve milestone-time snapshots as well as final summary. No dashboard needed.

**Dependency chain:** `M00 → M01 → M02 → M03 → M04 → M05 → M06 → M07 → M08 → M09 → M10`. Limited isolated feasibility tests may overlap. A later milestone may add game capabilities while the autonomous planner always pursues its own game-completion objective; do not hardcode checkpoint-specific action sequences to force the reporting milestones.

### Stage 08 experiment assignment

| Experiment | First consumer | Minimum decisive evidence / fallback |
|---|---|---|
| X08-01 PyBoy input/frame | M01/M03 | Real hold/release/tick behavior; adjust bounded pulse profiles from observed evidence |
| X08-02 approved position | M02/M05 | Position and map transitions match observations; uncertain returns `unavailable` |
| X08-03 approved party/bag/money | M02/M07 | Filtered projection agrees with UI; invalid fields omitted |
| X08-04 text/readiness/keyboard | M02/M03/M05 | Safe current-display pages/cursors and prompts; stop on uncertainty, not blind confirm |
| X08-05 model-wait/window responsiveness | M01/M04 | Single-owner clock remains paused; safe manual/close mode fallback |
| X08-06 chat/typed decision models | M04 | Structured output validated; cost cap; fallback or stop on error |
| X08-07 goal-directed route memory | **M04/M05** baseline, M08 recovery | Navigate new environment, remember traversed edges and unused leads; no supplied route |
| X08-08 strategic battle learning | M07/M09 | Encounter observation → compact relevant memory → improved next plan |
| X08-09 coordinated checkpoint + epoch | Emulator probe M01; **full implementation M04, first milestone proof M06** | Matching bundle, safe restore and stale reply rejection |
| X08-10 usage/latency/accounting | **M04** onward; compare later | Accurate event counters and model usage; no invented costs |

**Feasibility rules:** Test the chosen ROM/PyBoy version, text timings and model output in actual scenarios. Do not assume a published API alone proves the system works. No large model benchmark, general-purpose navigation stack or custom evaluation platform before the corresponding feature needs it.

## 6. First three milestones — executable-task drafts after owner authorization

The milestone handoffs must be written for **this new project**. No code, ROM or provider calls were executed when writing this plan. Each milestone has its own acceptance test and a safe stop condition.

### M00 — Clean bootstrap, not a legacy audit

**Objective:** Establish an independent repository and safe environment for a from-scratch Python implementation. **Inputs:** approved master specification, user-selected new project location and locally owned ROM path. **Scope:** minimal project metadata, ignored local assets, a candidate Python/uv/PyBoy profile, initial test commands, short `BOOTSTRAP_REPORT.md`. **Excluded:** inspecting legacy source to decide reuse, copying scripts/checkpoints to drive agent policy, changing old Git history, modifying legacy saves or secret configuration.

**Exit:** clearly documented new root, new Git status, safe ROM access plan and next runtime task. **Stop:** absent authorization to create project or move assets, unknown ROM provenance, or any risk of overwriting old files.

### M01 — Runtime, manual control and primitives

**Objective:** Build the smallest PyBoy shell with sole frame/input authority and reliable finite input release. Implement pinned tested PyBoy boot/close, `press(button,frames)`/`wait(frames)` via one Runner, copied evidence frame, manual-vs-Agent authority, simple emulator-only save/restore probe and monotonic event identity. **Excluded:** battle strategy, navigation scripts, planner or paid models.

**Acceptance:** T07-01, relevant source/epoch tests, real ROM interaction trace and an unchanged old repository. Report exact versions, commands and verified paths. **Stop:** stuck input, uncontrolled time advancement or incorrect save restoration.

### M02 — Observations and displayed information

**Objective:** Build immutable observations from frozen Runner captures and validate O1-NAV fields on the chosen ROM. Read only approved `(map_id,x,y)` and explicitly requested filtered own party/bag/money. Prototype **one** displayed-text/menu/cursor extractor and honestly return `partial/unknown` when not proven. Do not derive world map geometry, warp destinations, hidden battle stats or story flags.

**Acceptance:** stage tests for map/warp coherence, resource/UI agreement, source allowlist rejection, copied-frame freshness, Mom/choice/naming capture. Failure fallback is structured unknown or bounded display interpretation, not unauthorized RAM access. **Stop:** hidden data leaks, incorrect text declared complete, stale positions presented as current.

**M03–M10** follow §5 and must be given their own bounded handoff before coding. M04 must include enough navigation, current-goal interpretation and memory to support M05 without requiring a starter, battle engine or scripted path.

## 7. Full coding iteration protocol

Each authorized milestone follows the same loop:

1. **Orient:** inspect `AGENTS.md`/README, current approved spec/decisions, active handoff, verification record and Git status; note unrelated changes and initial failing tests. State the exact user-visible result to obtain.
2. **Plan just enough:** select smallest coherent file/contract changes, applicable fixtures and pass/fail signals. Identify unverified PyBoy/model assumptions and approve spend before calling an API.
3. **Implement narrowly:** modify only approved sources; prefer clear Python standard-library code and small adapters. Keep ROM secrets, saves, local config, `.git`, prior checkpoints untouched. Preserve backwards behavior outside scope.
4. **Verify bottom-up:** ROM-free contract tests first; then focused local emulator scenario; then a relevant end-to-end episode only if the feature exists. Record exact commands, exit codes, warnings and evidence IDs. Do not run long full-game tests for a simple helper change.
5. **Diagnose rather than brute-force:** if a test fails, identify earliest divergence and its owning layer. A justified change may invalidate a test only after updating the spec/gate under the proper authority. Repeat only needed tests after the change.
6. **Report:** completed scope, observed test results and unrun cases, evidence/paths, known defects, source-policy validation, usage and expense, deviations A/B/C/D, rollback and next recommended handoff. Do not use the word 'passed' for an unperformed scenario.
7. **Review/gate:** engineering lead/owner accepts, requests correction or blocks the milestone; update single active handoff, decision log and verification summary. Start next milestone only after authorization.

### Mandatory report format

```text
Milestone ID / title:
Status: PASS | PARTIAL | FAILED | BLOCKED (with reason)
Files changed (plus Git status):
What actually works now:
Acceptance criteria -> evidence -> result (one row each):
Commands run, exit codes, fixture/ROM profile:
Commands/tests NOT run and why:
Source-policy / permissions check:
Models and costs (reported, estimated with price source, or unknown):
Bugs, risks and regressions:
Deviations and required human decisions:
Rollback/recovery:
Suggested next milestone (not started):
```

A task is **complete** only after its specific evidence gate is met. 'The function returned without exception' is insufficient proof of dialogue completion, healed party, a defeated gym, or human-free gameplay. Record failure/partial status honestly.

## 8. Worked adaptation: dialogue/choice detection proves unreliable

**Scenario:** M02's extractor reads partial Mom text but marks an incomplete YES/NO cursor as selected; M03 test T07-08 shows an accidental confirmation after `advance_one_page`.

**Wrong response:** increase max A presses, make the controller wait hundreds of extra frames with no new evidence, reuse stale menu indices, or copy expected Mom/Oak strings from a walkthrough. Such patches obscure the root cause and can silently choose a wrong option.

**Required response:**

1. Preserve a small failing fixture with real before/after frames, action IDs, current epoch, decoder profile and the moment of incorrect cursor inference.
2. Identify earliest faulty boundary: rendered display vs tile/screen text mismatch, premature readiness, wrong menu-instance handling, or Controller ignoring `unknown`.
3. Test the smallest alternatives: one-page conservative actions; a narrower current-visible glyph reader; menu cursor inferred from current graphics; one on-demand VLM read of the same current frame. Compare exact critical selection correctness, uncertainty coverage, code cost and call cost.
4. Correct **locally** if it maintains the same information and action contracts (Level B), keeping `selected=null` when unreadable; update decoder test and `VERIFICATION.md`. If the only proposed fix requires reading unapproved menu RAM, unseen scripts or broad hidden state, classify as Level C and **request approval**, not an automatic fallback.
5. Propose an amendment containing the failing evidence, affected Stage 08 §5/§6, Stage 03/04 provenance rules, T07-06/08, updated M02/M03 criteria and reversible fallback.
6. Re-run targeted tests; record whether the result passes or still returns safe `uncertain`. Report that the helper is incomplete if it cannot reliably choose; retain bounded manual-debug capability. Only resume the next milestone after the gate is genuinely met.

**Generalization:** A disagreement with a design instruction is not disobedience when backed by a reproducible contradiction. It is an obligation to surface the error, preserve trustworthy evidence and recommend the smallest safe correction.

## 9. Lightweight documentation and logging standards

- **Canonical architecture:** Stage 08 master; accepted amendments linked in a short `DECISIONS.md` rather than duplicated full design rewrites in the coding repository.
- **Active work:** one `CURRENT_MILESTONE.md` and small `AGENTS.md` if helpful; supersede the active file after approval instead of committing ten stale agent handoffs.
- **Verification:** `VERIFICATION.md` holds latest successful commands, tested PyBoy/ROM profile, fixtures and open risks. Run-specific machine-readable `runs/<run_id>/manifest.json`, `events.jsonl`, `summary.json` and sparse `evidence/` are local ignored outputs.
- **Continuity:** each handoff includes repo status, accepted decision IDs, dependency, acceptance IDs, last known good checkpoint or fixture manifest, and exact next action. Chat transcripts aren't canonical state.
- **Autonomous milestones:** a short `milestone_event` record contains candidate/confirmed status, observed evidence references, report trigger identity, metric snapshot, checkpoint generation/manifest reference and any error. Counter accounting is ordinary deterministic code, not generated model text. Do not count a checkpoint as saved without a committed manifest.
- **Quality:** tests and captures are evidence, not decoration. Use a concise before/after example for a critical bug. Avoid raw secrets, entire model responses, verbose repeated screenshots or hidden source values in logs.

### Minimal run manifest fields

`run_id`, `episode_category` (including `TARGETED-AUTONOMY-TEST` for M05), `observation_policy`, `knowledge_tier`, `ROM_hash` (not ROM bytes), PyBoy version, Python/versioned dependencies, model IDs/provider roles and prompts/config hashes where relevant, start checkpoint identity, timeline/epoch, human intervention status, declared fixture conditions, **main Agent objective**, milestone-report vocabulary and results. Track controller actions and confirmed coordinate movements separately. Costs not returned by providers remain `unknown` unless a dated/recorded rate makes an explicitly estimated amount possible.

## 10. Human review gates, budget rules and handoff approval

**Owner approval required before:** first production code edit; starting each new milestone; any Level C material change; observation-policy privilege change; model/provider spend above a user-approved cap; destructive Git/filesystem operations; altering acceptance conditions after a failing run; adding LangGraph/model training/large dependency/service; and treating guided/manual rescue as autonomous success. Owner may authorize bundled small internal tasks within a milestone without approving each commit.

**Budget defaults:** no paid model calls until the owner states an explicit spend cap; no invented price/model availability guarantees. Runtime and API wall-clock limits should be defined per task before live tests; no unbounded looping or background watch. A failed provider request consumes budget if billed and never repeats a controller action.

**Gate package to the owner:** concise status and working demonstration; requirements/tests passed/failed/not run; `git diff --stat` and file list; exact commands/fixtures/provenance; decision changes and rollback path; whether any human interventions occurred; next handoff. The owner should be able to reject the next milestone without losing a coherent runnable state.

## 11. Handoff from Stage 09 to engineering

**First required execution task is M00 clean bootstrap only**, after owner authorization. Use companion `MILESTONE_00_BOOTSTRAP_DRAFT.md`. Do not run an old-code audit, integrate legacy route logic, or change the old repository. M01/M02 drafts in §6 become executable only after bootstrap facts and separate milestone approvals.

**Proposed decisions made in Stage 09 (revised per owner):** D09-01 M00 clean bootstrap from scratch, no legacy audit; D09-02 M01–M10 vertical slice order with M05 navigation smoke before starter and passive gameplay milestones; D09-03 milestone and four-level autonomy gate; D09-04 evidence-first spikes and existing T07 test reuse; D09-05 one active handoff/decision/verification trio; D09-06 no paid model calls without cap; D09-07 coordinated checkpoint delivered incrementally (emulator M01, full Agent M04); **D09-08** Agent-triggered milestone snapshots with deterministic counters/atomic checkpoint writer; **D09-09** one broad main-game goal, not a list of milestone subgoals. All are **proposals for owner review**, not asserted completed implementation.

**Explicit limitations:** No new project bootstrapping or local environment probe, PyBoy test, ROM checksum, installed version check, GUI test, provider call, battle run, or measured performance was performed to create this guide. No specific local path, frame count, model endpoint, numerical benchmark threshold or Codex automation setting is presented as experimentally verified.

## 12. Source and reference notes

**Primary internal authority:** revised `MASTER_TECHNICAL_SPEC.md` (Stage 08 v1.1), its exact Stage 00–07 source versions (Appendix A), and `00_RESEARCH_PROTOCOL.md`. Refer to Stage 07 T07-01…26 rather than creating a competing evaluator. The Stage 08 contract is the tie-breaker for field names, run epochs, statuses and information access until a duly approved amendment supersedes it.

**External reference material verified for planning on 5 November 2026:**

- PyBoy API: https://docs.pyboy.dk/api/pyboy.html (frame/input/save capabilities; still requires local verification).
- OpenAI Codex repository rules: https://developers.openai.com/blog/custom-code-review-rules-for-codex (small, scoped `AGENTS.md` conventions; guidance only).
- OpenAI Codex engineering workflow: https://developers.openai.com/cookbook/examples/gpt-5/codex_prompting_guide (root-cause debugging and evidence-driven edits; guidance only).
- uv lock/sync semantics: https://docs.astral.sh/uv/concepts/projects/sync/ (pin and run reproducibly once an actual project and lockfile exist).
- pytest documentation: https://docs.pytest.org/en/stable/how-to/usage.html (targeted test execution; concrete test node IDs come from repository audit).

These sources do not prove our ROM compatibility or the local state of the user's repository; M00–M03 explicitly test those facts.
