# Stage 08 — Integration Notes and Master Document Review

**Status:** Owner-review aid, not a second architecture authority.

## Exact latest source versions used

- Stage 00: `pokemon_agent_stage_00/STAGE_00_PROJECT_CHARTER_AND_RESEARCH_SPEC.md`
- Stage 01: `pokemon_agent_stage_01/STAGE_01_REQUIREMENTS_AND_AUTONOMY_SPEC.md` (provisional approval, K1)
- Stage 02: `pokemon_agent_stage_02/STAGE_02_RUNTIME_AND_TOOLS_SPEC.md`
- Stage 03: `pokemon_agent_stage_03_revision_12/STAGE_03_ENVIRONMENT_AND_PERCEPTION_SPEC.md` (**v1.2; includes the approved player resources**) 
- Stage 04: `pokemon_agent_stage_04/STAGE_04_CONTROLLER_AND_FEEDBACK_SPEC.md`
- Stage 05: `pokemon_agent_stage_05_revision_02/STAGE_05_AGENT_PLANNING_AND_MEMORY_SPEC.md` (v0.2; owner clarifications and Stage 06 handoff take precedence)
- Stage 06: `pokemon_agent_stage_06_revision_11/STAGE_06_GAMEPLAY_CAPABILITIES_AND_SKILLS_SPEC.md` (v1.1 goal-directed exploration)
- Stage 07: `pokemon_agent_stage_07/STAGE_07_EVALUATION_AND_FEASIBILITY_SPEC.md`
- Stage 08 commissioning: `pokemon_agent_design_pack_v2/08_TECHNICAL_SPEC_SYNTHESIS.prompt.md` and `00_RESEARCH_PROTOCOL.md`.

## Major consistency corrections

1. Stage 03 v1.2 — not older Stage 03 — is authoritative for position and resource reads.
2. Stage 05's older language about player-resource approval and one suspended task is superseded by the owner's resource approval and Stage 06's minimal nested task records.
3. Controller termination, skill task status and milestone verification are separate evidence levels.
4. A game ID/coordinate is only a local reference; semantic place naming and edges are learned by the Agent.
5. Goal-directed exploration, compact battle learning and model-training prohibition are explicit owner-approved requirements.
6. Observation access policy applies equally to Controller monitoring and Agent decisions; no covert RAM fallback.
7. UI/readiness/ROM profiles are subject to tests even when a design contract has been finalized.

## Pending engineering, not pending product approval

Implementation gates X08-01 through X08-10 in the master document. In particular, a successful title-screen helper or PyBoy wrapper read is not proof that automated dialogue parsing, resource consistency or SDL manual handoff works on the user's ROM. Stage 09 should schedule these early.

## Review checks before approving this master

- The full spec documents **exactly one actor that can advance game time**.
- Approved RAM access is restricted to map ID/X/Y and requested own resources.
- Every action has a bounded stop reason plus evidence, and no helper can silently confirm a choice.
- Task stack, memory, observation IDs and coordinated checkpoints share a valid timeline.
- Old failure scenarios and new goal-directed exploration/battle learning tests are preserved.
- Optional model/framework alternatives are clearly deferred, not accidentally mandatory.
- No claims of running unperformed emulator/model tests.

**No production repository or ROM was accessed or changed during this synthesis.**


## v1.1 owner-directed implementation amendments (5 November 2026)

- **D08-13** Fresh implementation, legacy assets protected; Stage 09 M00 becomes clean bootstrap, not code-audit/reuse decision.
- **D08-14** Explicit early building-to-building test is a targeted capability assessment; continuous main Agent objective is beat the game. Starter/first win/parcel/capture are observed milestones rather than delegated mandatory planner subgoals.
- **D08-15** The Agent/Coordinator initiates milestone candidate reports, but deterministic counters, evidence records and coordinated savestates are written/verified by Runner. Distinguish candidate, confirmed, pending_review and save_failed states.
- **Traceability:** Stage 07 revision adds T07-23..26; Stage 09 v1.1 M04/M05/M06 integrate their first consuming gates. No change to Stage 03 source policy or Stage 04 Controller mechanics.
