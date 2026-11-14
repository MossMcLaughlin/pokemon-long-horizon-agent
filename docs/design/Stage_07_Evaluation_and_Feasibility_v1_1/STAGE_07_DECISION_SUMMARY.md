# Stage 07 — Decision Summary (v1.1)

**Revision date:** 5 November 2026 · **Status:** Owner-directed addition to evaluation requirements; no tests run.

The minimal evaluation philosophy remains: `pytest`, a few local PyBoy fixtures, JSONL action/model/event logs, and evidence at meaningful boundaries. Reliability and autonomous game progression come before optimization or broad model comparisons.

## Changes from the previous specification

- **New first autonomy test:** `T07-23`, a directed capability test from a fresh playable new game. Agent must leave the starting house, cross outdoors and enter another building, without a hardcoded route. Simply descending stairs does not pass.
- **Broad main-game objective:** `T07-26` requires that main autonomous runs are instructed to beat Pokémon Blue—not forced through a sequence of starter/parcel/capture subgoals. These are reported as events when they naturally occur.
- **Agent-triggered milestone record:** `T07-24` requires Agent/Coordinator recognition and observed evidence, while runtime handles proper current-state save and metrics snapshot. Candidate, confirmed, pending review and checkpoint-save failure are distinct.
- **Accurate low-cost counters:** `T07-25` checks controller attempts, confirmed movement, emulated frames, wall time including inference, fainting/blackouts, API calls/usage/expense and recovery. Restore cannot double count.
- **Run categories:** directed tests are labeled `TARGETED-AUTONOMY-TEST`, never fresh-game complete autonomy. Checkpoint episodes remain separate from uninterrupted runs.

**No architecture expansion:** The observation policy, Controller, memory, no-LangGraph/no-training decision and the rest of Stage 07 tests remain unchanged. This adds a small reporting/checkpoint contract, not a dedicated benchmarking platform.
