# Stage 06 v1.1 — Decision Summary

**Status:** Revised provisional domain specification based on owner feedback, 4 November 2026. **Full document:** `STAGE_06_GAMEPLAY_CAPABILITIES_AND_SKILLS_SPEC.md`.

## What changed and why

1. **Exploration now follows the active goal.** The Agent should prefer paths that plausibly advance a destination or directional clue (e.g., “the next gym is north”), not automatically visit every reachable frontier. It remembers unrelated branches, such as “possible path east,” as *unexplored leads* for future backtracking. It does not mark a lead as a traversed path until traversal is observed. **Why:** efficient navigation requires intent and memory, not complete map coverage.
2. **A blocked route triggers bounded reconsideration.** The Coordinator can retrieve deferred leads, check new evidence, try a plausible detour, or escalate to the planner. NPC directions are attributed claims, not guaranteed truths. **Why:** both unnecessary exploration and dogmatic acceptance of a misleading clue cause wasted actions.
3. **Battle memory becomes selective.** Ordinary wild encounters update current resources and keep minimal event traces; an important trainer battle, surprising mechanic or gym defeat yields a concise lasting encounter profile and informs future strategy. **Why:** preserve learning value without bloating persistent memory or model context. Battle strategy remains modular and capable; it is not highest-damage-only and trains no model weights.
4. **On-demand player resources are now owner-approved.** The Agent may request filtered read-only party, inventory and money data without entering those menus. The authorization covers UI-equivalent player data, **not** raw wrapper access, hidden attributes, enemy information, game flags or map geometry. Actual ROM-specific field readers still require validation. **Why:** avoid mechanical UI work when the emulator can safely provide player-owned facts.
5. **No LangGraph, no model training.** Retain one strategic planner, deterministic Coordinator, bounded skills and interchangeable pretrained model backends. **Why:** harness simplicity and model plug-and-play matter more than framework breadth.

## Practical example

**Goal:** find a town believed to be north. **Navigation:** follow observed northward connections; notice an east branch but record it as unvisited instead of exploring. **Interruption:** a battle occurs; suspend route, resolve, re-localize using approved map ID/X/Y. **Blocked north:** recover the east lead, consider it alongside new evidence, and plan a detour. **If gym battle is lost:** remember observed opponent facts and revise preparation without accessing the hidden roster.

## Updated handoff

Stage 07 now adds **GSK-19–22**: directional exploration and deferred leads; contradictory NPC information; selective battle memory; authorized player resource reads. A short Stage 03 amendment `AM03-05` records the resource authorization without retroactively treating the earlier unapproved policy as approved at its original writing date. Stage 08 should merge these changes into the master specification.

**Approval recommendation:** Accept this as the current Stage 06 design direction, keeping exact algorithms and ROM adapters subject to Stage 07 experiments and Stage 08 contract integration.
