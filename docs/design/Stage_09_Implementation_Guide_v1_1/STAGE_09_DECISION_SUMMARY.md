# Stage 09 — Decision Summary (Revised v1.1)

**Status:** Owner-directed revised proposal, 5 November 2026. No code implemented.  
**Main document:** `IMPLEMENTATION_GUIDE.md`.

## Major changes and why

1. **Start fresh.** M00 is a clean repository/bootstrap task, **not** a legacy code audit or migration. Preserve the old repo, ROMs, saves and private files, but don't reuse old scripts or architecture. This follows the owner's preference to avoid design drift and inherited complexity.
2. **Test navigation before expecting a starter.** M04 must already include a functioning decision loop and basic goal-directed navigation. M05 performs a **directed autonomous smoke test**: from a fresh playable game, leave the starting house, travel outdoors and enter a *different* building without an authored route. The test requires recognizing a real outside→new-interior transition, not just going downstairs.
3. **Broad game goal thereafter.** Main gameplay receives the objective **beat Pokémon Blue**. Starter acquisition, first winning battle, Oak's parcel delivery, first Pokémon capture, Brock and subsequent milestones are *events to recognize and report*, not a list of mandatory actions supplied to the planner. The Agent can decide its own intermediate goals.
4. **Agent-recognized milestone, machine-accounted evidence.** The Agent identifies milestone candidates from approved observations; the Runner handles reliable cumulative counts and writes a coherent emulator+Agent+metrics checkpoint at a safe boundary. Confirmation uses actual evidence, and a failed save is never reported as successful.
5. **Tiny eval capability from the first autonomous run.** Track attempted actions, confirmed movement, frames, wall time, faint events/blackouts, model calls/cost and recoveries. Snapshot metrics at meaningful milestones; defer benchmarking and dashboards.
6. **Keep the previous architectural constraints.** Single Runner, bounded Controller, O1-NAV map/X/Y and on-demand own resources, learned routes rather than hidden maps, pluggable finished models, no LangGraph/training, strategic battles, nested interruptions, owner-approved material deviations.

## Updated milestone flow

`M00 clean bootstrap → M01 Runner → M02 Environment → M03 Controller → M04 minimal Agent+navigation+metrics → M05 autonomous building-to-building test → M06 broad gameplay/starter event → M07 early combat and parcel event → M08 first catch, healing and interruption recovery → M09 Brock → M10 Champion`.

Milestone events can occur in another order; milestones denote *engineering gates*, not prescribed gameplay sequencing. Checkpoint tests and smoke tests remain honestly labeled, not counted as uninterrupted fresh-to-Champion success.

## Limitations and review

No local ROM or emulator validation was performed, and software/model contracts remain to be tested. The modifications affect Stage 09 substantially, require conforming clarifications in Stage 08 and Stage 07, and **do not change** the permitted game-state information or require modifications to Stages 00–06. Accept v1.1 provisionally before asking Codex to implement M00.
