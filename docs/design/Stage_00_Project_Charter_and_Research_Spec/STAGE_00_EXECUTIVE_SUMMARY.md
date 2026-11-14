# Stage 00 — Owner Review Summary

**Status:** Proposed, awaiting approval. **Role:** Define the mission and research rules, *not* the final game-controller implementation.

## What we will build

A small, Python-first autonomous Pokémon Blue agent using PyBoy. The agent observes and acts through real Game Boy controls, handles unexpected events, remembers what happened, plans over longer horizons and uses rules or cheaper computation when an LLM is unnecessary. **Defeating Brock** is the first major milestone; **winning against the Champion** is the long-term objective. A fixed successful route is not evidence of autonomous planning.

## Decisions and why

- **Three responsibilities plus one Runner:** Environment reports world state; Controller executes bounded actions and returns actual outcomes; Agent plans and decides; Runner owns PyBoy and input authority. This addresses the coupling that broke the previous starter script without adding separate services.
- **Feedback and uncertainty are mandatory:** A `step` may turn, move, warp, block or time out. A dialogue helper must report pages actually read and stop safely at choices. Unexpected transitions are observations, not automatic exceptions.
- **Keep perception strategy open:** Screen-only, tile/sprite, read-only emulator data and hybrid approaches must be compared. Choosing now would risk optimizing the wrong problem.
- **Smallest practical intelligence:** Start from one logical agent with deterministic skills; add orchestration frameworks or subagents only when measured benefits justify them.
- **Preserve good work:** Audit before rebuilding; keep Git, ROMs, saves, checkpoints and config. Old failures become regression scenarios.
- **Agent judgment without uncontrolled drift:** Research agents may improve local design proposals and challenge bad instructions; changes to project goals, permitted state access, major architecture or costs require approval. Impossible/destructive instructions stop affected work.

## Workflow

Stage **01–07**: research and produce complete *domain specifications* and short summaries. Stage **08**: reconcile all modules into the authoritative technical specification. Stage **09**: write implementation milestones and coding-agent protocol. Actual coding is separately approved. Every stage ends with an evidence-backed handoff and a review gate.

## Pending choices, not blockers today

We still need research and policy decisions on allowed game knowledge, read-only RAM vs visual observations, exact button/dialogue timing, model routing, map memory and whether the old repository's runtime can be reused.

**Requested review:** Approve Stage 00 as the commissioning baseline, or amend the project principles and scope before starting Stage 01.
