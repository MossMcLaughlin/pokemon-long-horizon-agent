# Milestone Coverage Audit — M00–M10

**Status:** Documentation coverage review; **not** gameplay verification or a new milestone plan.

**Sources examined:** Latest packaged Stages 00–09, notably Stage 09 v1.1 §5/§6/§9, Stage 08 v1.1 §§1, 5–11 and owner amendment, Stage 07 v1.1 §§5, 7–8, and Stages 03–06. Every planned milestone M00–M10 is represented in the implementation guide, master specification or both.

## Milestone-to-architecture crosswalk

| Milestone | Implementation requirement | Technical specification and supporting gate | Coverage conclusion |
|---|---|---|---|
| M00 | Fresh Python/uv repository, isolated assets; no audit or reuse of old code | Stage 09 §3, §5–6 and `MILESTONE_00_BOOTSTRAP_DRAFT.md`; Stage 08 M08-13 | Covered; exact path/ROM supplied only at execution |
| M01 | PyBoy Runner, button/wait/release, manual mode, frozen screen, emulator save probe | Stages 02, 04; Stage 08 GATE-RUNTIME; Stage 07 T07-01/16/17 | Covered; must calibrate on ROM |
| M02 | Approved O1-NAV observations: map ID/X/Y, requested own party/bag/money, displayed text/menu | Stage 03 v1.2; Stage 08 GATE-NAVPROFILE, GATE-DISPLAY, GATE-RESOURCE; Stage 07 T07-06/08/15/21 | Covered; readers/decoder must be validated |
| M03 | Bounded controller movement, dialogue, menus/naming, event/interrupt feedback | Stage 04; Stage 08 GATE-CONTROL; Stage 07 T07-02–09 | Covered; historical Mom/Oak/stairs regressions mandatory |
| M04 | Minimal planner/Coordinator, structured memory, goal-driven navigation, model adapters, metrics and synchronized checkpoints | Stages 05, 06; Stage 08 §§7–10; Stage 07 T07-16/17/20/25 | Covered; initial implementation deliberately small |
| M05 | Autonomous directed house → outdoor → different building test, without scripted route | Stage 09 GATE-NAV-SMOKE; Stage 08 GATE-NAV-SMOKE; Stage 07 T07-23 | Covered; goal is permitted **only** in this directed capability test |
| M06 | Start broad 'beat the game' Agent run, detect starter acquisition, report evidence and checkpointed metrics | Stage 09 GATE-STARTER, Stage 08 GATE-STARTER/MILESTONE-RECORD; Stage 07 T07-24/26 | Covered; starter is not forced as an input goal |
| M07 | Early strategic/tactical battle, NPC/quest interpretation, first win and Oak's parcel event | Stage 06 battle/interaction; Stage 09 M07; Stage 07 T07-09/13/14/24 | Covered; accomplishments are reported when observed, not guaranteed in fixed order |
| M08 | Capture, heal/items/party, nested interruption recovery and selective alternate routes | Stage 06 skills; Stage 08 GATE-ROUTE-BATTLE; Stage 07 T07-10–12/24 | Covered; first catch event belongs to reporting layer |
| M09 | Gym planning/tactics, learning from defeats, defeating Brock | Stage 06 battle memory; Stage 08 GATE-BROCK; Stage 07 T07-13, SP-08 | Covered; no secret opponent roster |
| M10 | Remaining story progression, field moves, puzzles and Champion victory | Stage 06 later-game skills; Stage 08 GATE-CHAMPION; Stage 07 E5; Stage 09 M10 | Covered at **high level** only; must split into bounded sub-handoffs as actual gameplay reveals needs |

## Cross-cutting coverage

| Concern | Covered in |
|---|---|
| One strategic planning authority, deterministic Coordinator, no LangGraph | Stages 05, 08, 09 |
| Swappable pretrained models, OpenRouter preferred, typed-decision adapter, no training | Stages 05, 08, 09; Stage 07 T07-20 |
| Known-route pathfinding, goal-oriented exploration, storing unvisited leads | Stages 05, 06 v1.1, 08; Stage 07 T07-10/11 |
| NPC/building semantics are learned; numeric map IDs are not place labels | Stages 03 v1.2, 06, 08 |
| Four memory categories, selective durable facts and limited battle memory | Stages 05 v0.2, 06 v1.1, 08 |
| Parent/child task suspension, battle interruptions, goal/escalation recovery | Stages 05, 06, 08; Stage 07 T07-09/12 |
| Agent-recognized milestone vs verifier outcome vs actual checkpoint result | Stages 07 v1.1, 08 v1.1, 09 v1.1 |
| Continuous counters: actions, confirmed steps, fainting/blackouts, emulator frames, wall time, model use/spend | Stages 07–09; Stage 07 T07-25 |
| No privileged map/collision/hidden information; only approved read-only player data | Stage 03 v1.2, Stage 08 O1-NAV-v1.2, Stage 09 §1 |
| Model uncertainty, no-progress recovery, bounded controller, safe manual takeover | Stages 02, 04, 05, 08; Stage 07 tests |

## Findings and recommended follow-ups

**Finding A — no missing milestone.** All M00–M10 objectives are assigned and linked to supporting specifications/verification. The architecture supports the full intended *scope*, but no implementation or real-ROM validation has yet been performed.

**Finding B — corrected editorial mismatch in this reviewed folder.** Stage 08 §11 referred to 22 Stage 07 tests; Stage 09 §12 pointed to T07-01…22. Stage 07 v1.1 actually has **26** after T07-23–26 were added. The two cross-references were updated in these packaged copies. No technical interface or milestone was changed.

**Finding C — M10 needs progressive scoping.** M10's 'complete remaining game' objective is intentionally open-ended and not yet broken into individual executable coding handoffs. Before M10 starts, create scoped submilestones when the Agent encounters genuinely unsupported mechanics (e.g., field moves or puzzles), without hardcoding story goals or world routes into the planner.

**Finding D — M05 reporting detail.** Metrics collection is present by M04 and mandatory proof for reporting starts by M06. For ease of inspection, the engineer should also export a **run summary and metric snapshot for the M05 navigation smoke test**, even though M05 is not a main-game milestone. A coherent checkpoint is useful but should not be claimed committed unless actually saved.

**Finding E — source of implementation truth.** Stage 09's M00–M10 plan is authoritative for build order; Stage 08 is authoritative for architecture and information policy. Stage 07 is the test register. Earlier documents add rationale, not alternate milestone ordering. Stage 09 requires fresh milestone handoffs with concrete test results and owner gating; the entire M00–M10 plan is **not** a substitute for per-milestone task specifications.

**Audit limitations:** This is a document coverage review only. It does not establish the correctness, actual feasibility, or measured cost of any unimplemented feature.
