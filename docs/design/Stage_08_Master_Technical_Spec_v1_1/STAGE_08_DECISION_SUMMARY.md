# Stage 08 — Master Architecture: Decision Summary

**Version:** 1.1, owner-directed implementation-gate clarification, review candidate — 4 November 2026  
**Full document:** `MASTER_TECHNICAL_SPEC.md`

## What we are building

A compact Python autonomous agent that can finish **Pokémon Blue** using PyBoy. It observes the current game, chooses meaningful goals, delegates known actions, learns routes and relevant facts, handles interruptions, and updates strategy when wrong. **Brock is the first substantial milestone; defeating the Champion is the full-game goal.** The purpose is **agent harness engineering**, not model training or proving screen-only control.

## Eight core decisions

| Decision | Rationale |
|---|---|
| **One PyBoy Runner owns input and time.** | Prevent race conditions, stale decisions and corrupt checkpoints. |
| **Environment is structured and selective.** | Use in-memory frames when needed, validated displayed text/menu information, current numeric map ID/X/Y, and on-demand own party/bag/money; no hidden map geometry or enemy secrets. |
| **Controller executes finite, monitored actions.** | Turning, doors, Mom/Oak dialogue and wild battles must produce truthful outcomes rather than fatal route-script errors. |
| **One planning Agent plus deterministic Coordinator.** | A capable LLM handles goals/replanning; ordinary Python code manages tasks, progress, memory and escalation. |
| **Multiple swappable finished decision models, but no training.** | OpenRouter preferred for chat models, separate narrow Jev/typed-decision adapter as required; deterministic rules and algorithms are used when sufficient. |
| **Exploration is goal-directed.** | BFS over learned traversed paths; follow goal-relevant new leads and save unvisited alternatives; don't map the world indiscriminately. |
| **Battle strategy is modular and remembers important outcomes.** | Separate encounter preparation from per-turn tactics. After a gym loss, use observed opponent facts to change the next attempt. Routine battles don't bloat memory. |
| **Simple four-part memory, coherent checkpoints and basic metrics.** | Working, spatial, semantic, episodic; JSON/JSONL first, optional vector database later; track success, actions, fainting, cost and elapsed time. |

## What is *not* approved

No hidden current map labels, collision/walkability maps, warp destinations, event flags, RNG or unrevealed opponent information. No direct ROM mutation in autonomous gameplay, fixed button walkthrough as agent policy, LangGraph, independent input-writing subagents, model training or automatic endless retries.

## The most important interface rules

1. **Observation:** Every decision-relevant fact records a current observation reference, evidence/source and known/partial/unknown/stale status.
2. **Action:** A bounded request can `complete`, be `interrupted`, be `uncertain`, or expire; its result separately describes actual game events. `completed` does **not** mean “quest achieved.”
3. **Tasks:** The Coordinator holds the active task plus parent/suspended tasks. A wild battle can interrupt healing, which interrupts exploration; tasks resume only from fresh evidence.
4. **Memory:** Facts are stored with attribution. “NPC claimed road is blocked” is not the same as an observed blocked road.
5. **Models:** A model proposes an allowed action/plan; validation occurs **before** Controller inputs. Provider retries never replay button actions.
6. **Restarts:** A valid checkpoint includes emulator state, agent memory/task state and timeline metadata. An old model answer is rejected after restoration/manual takeover.

## What remains unverified

The selected Pokémon Blue ROM/profile, PyBoy version compatibility and input timing; accurate displayed-text extraction and cursor/readiness detection; position/resource synchronization during transitions; window behavior during API waits; model adapters, accuracy, latency and expense. Each has a specific test and conservative fallback in the full document. No emulator tests have yet been run for this Stage 08 synthesis.

## Additional owner decisions carried into v1.1

- **Implement from scratch:** new independent codebase; old source and routes must not dictate design. Preserve legacy ROMs/saves/repositories.
- **Test navigation before starter:** an explicit one-off autonomous smoke test navigates from the home building to another building via an outdoor scene. This is a test objective, not a mandatory quest goal.
- **Main goal is beat the game:** intermediate events (starter, first winning battle, Oak parcel delivered, first catch, Brock) are discovered/recognized by Agent and logged, not given as stepwise instructions.
- **Milestone metrics/checkpoints:** Agent recognizes the event; runtime accurately counts and atomically saves emulator + Agent + metrics together. A self-declared milestone remains pending until evidence supports it.

## Engineering order after approval

Stage 09 will translate this document into bounded implementation tasks. The intended working slices are: **Clean bootstrap → PyBoy/runtime/observations/controller → basic autonomous planning/navigation → building-to-building smoke test → broad gameplay with passive milestone reporting → early battle/parcel/capture → recovery and gym strategy → Brock → Champion.**

**Recommendation:** Approve Stage 08 as the architecture baseline subject to any owner edits. Do **not** freeze hypothetical frame counts, decoder implementations or model endpoints without the specified experiments.
