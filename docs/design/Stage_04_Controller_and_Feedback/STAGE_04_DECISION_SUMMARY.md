# Stage 04 — Controller & Feedback: Decision Summary

**Date:** 3 November 2026  
**Status:** Provisional research-stage proposal for owner review  
**Companion:** `STAGE_04_CONTROLLER_AND_FEEDBACK_SPEC.md`  
**Inherits:** Stage 03 v1.1 approved `O1-NAV` map ID and X/Y reads; no hidden map/quest data; Agent owns semantic locations and learned routes.

## Main recommendation

Build **one simple Python Controller**. It sends legitimate Game Boy inputs via Stage 02's sole-emulator-owning Runner, makes short observations through Stage 03's Environment, and returns a **bounded result explaining what actually happened**. It is not another AI agent, path planner, game-state editor, or scripted walkthrough.

## What we are choosing, and why

| Question | Recommendation | Why |
|---|---|---|
| What should the Controller expose? | All eight buttons and bounded wait; `step()` and `advance_one_page()` as the first two state-aware helpers | Few moving parts; avoids model calls for mechanical details |
| Should we automate full dialogue at once? | **Eventually**, after reliable page/cursor capture; start page-by-page | Prevents repeating old Mom/Oak failures and accidental selections |
| What does a Controller response mean? | Report **termination reason separately from observed outcome(s)**, with before/after frame IDs, evidence and uncertainty | A battle, door or unexpected map transition is a normal game event, not a fatal code exception |
| How do we know movement happened? | Compare approved, **validated** map ID/X/Y values, plus mode/scene evidence | Handles turn-only inputs and transitions; doesn't require hidden collision data |
| What happens on a new menu/choice? | Stop and return labels plus current cursor evidence, or say selection is unknown | Agent—not Controller—chooses YES/NO, starter, move, item or name |
| What if a route is interrupted? | Stop/release, return battle/transition event; Agent or Stage 06 Skill owns resumption | Route memory and strategy remain outside Controller |
| Should Controller use LangGraph or multiple LLM agents? | **No** in the baseline | Deterministic local work does not justify extra agents/framework overhead |

## Practical examples

**Going downstairs:** `step(down)` observes a map transition and returns `interrupted: scene_transition`, optionally with validated new map ID/X/Y. It **does not** crash because it expected one ordinary tile movement.

**Talking to Mom:** `advance_one_page()` waits until a page is credibly readable, records what was observed, presses A once if safe, and checks what changed. A longer helper may repeat this but must stop at a choice, unknown mode, scene change, no progress or a budget limit. It never invents missing dialogue or assumes a fixed number of A presses.

**Professor Oak's scripted approach:** Movement is interrupted when scripted NPC motion/text appears. The Agent can request bounded waiting or dialogue advancement as the cutscene changes phase. No `wait_until_lab()` assumption.

**Wild encounter during a Pokémon Center detour:** The Controller reports `battle_started`. The Agent retains its destination and suspended task; after the battle a fresh location observation permits route resumption or replanning.

**Naming Pokémon:** This is an interactive keyboard, not ordinary dialogue. The baseline must recognize it and avoid pressing A blindly. A specialized naming helper is optional later.

## What remains experimental

- Real PyBoy press, release and tick timing (including different starting directions and menu repeat behavior).
- Whether displayed text can be reliably identified as complete/ready, including blinking/no-arrow waits, scrolling and partial pages.
- Whether the approved O1-NAV map ID/X/Y reader stays reliable through stairs, cutscenes, battle and restore.
- Whether manual takeover and cancellation can safely release inputs and reject stale decisions in the selected runtime.
- Whether long dialogue/path helpers reduce overall agent calls and cost enough to justify extra code.

The full specification contains **18 candidate tests** (`CTRL-T01`–`CTRL-T18`) plus shared Stage 02/03 gates; it proposes no fixed frame timing constants or fabricated benchmark results.

## Provisional approval recommendation

Approve the **architecture and feedback principles** now, but **do not freeze timing constants, exact JSON fields or long-helper behavior** until Stage 07 experiments and Stage 08 integration. No production code or game state has been changed in Stage 04.

**Next:** Stage 05 — Agent, Planning & Memory. The Agent must consume controller termination/outcome evidence, manage goals and spatial memory, escalate uncertain cases, suspend/restart interrupted tasks and avoid unnecessary model calls.
