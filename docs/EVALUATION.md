# Evaluation

How runs are measured and compared. Code: `src/pokemon_agent/evaluation.py` (reads recorded files only) and
`benchmark.py` (milestones checked by code during a run). Decisions: D-021 (milestones), D-096 (reports).

## Commands

```
uv run pokemon-agent report RUN011            # reports/RUN011.md + .json (all sessions of the run)
uv run pokemon-agent report --all             # every run + reports/LEADERBOARD.md (official RUNnnn only)
uv run pokemon-agent compare RUN010 RUN011    # reports/compare-RUN010-vs-RUN011.md
```

Every `pokemon-agent run` writes its run's report when it ends (all sessions so far).

## What counts as a run

A run is every session with the same run name (`--run-name RUN011` on the first session; resumes keep it). Official
runs are named `RUNnnn`, start from the new-game fixture with the single goal "Play and beat Pokémon Blue" (label
AUTONOMOUS-NEW, then AUTONOMOUS-CHECKPOINT on resumes) and are recorded. Tests (TEST-…, TARGETED-AUTONOMY-TEST)
often resume from an official run's checkpoint and so carry its milestones and counters; they are reported, but never
ranked.

## Progress (first)

The **story ladder**: 24 milestones in the game's usual order, each checked by code from allowed reads and the agent's
own records, never from a model's claim: starter, first trainer win, Viridian City, OAK's PARCEL received and
delivered, Pokédex, Pewter City, BOULDERBADGE, Cerulean City, CASCADEBADGE, Vermilion City, THUNDERBADGE, Lavender
Town, Celadon City, RAINBOWBADGE, Fuchsia City, SOULBADGE, Saffron City, MARSHBADGE, Cinnabar Island, VOLCANOBADGE,
EARTHBADGE, Indigo Plateau, Hall of Fame. **Progress = ladder milestones reached**; "furthest" is the last one
reached. Other milestones (first wild win, first catch, party of 6, levels 20–50) are reported but not on the ladder.

## Effort (the efficiency of getting there)

At each milestone the run's cumulative numbers are recorded: model calls (by role), prompt and completion tokens, cost
in USD (as reported by the provider), wall time, game time, decisions, steps. The report shows them per milestone
and **calls since the previous milestone** (where the effort went). Totals: calls, tokens, USD, wall and game hours.
Rates: calls per ladder milestone, tokens per call, seconds per call, decisions and steps per call.

## Behaviour (why)

Counted from `events.jsonl`: invalid-reply rate, fallback answers (primary model failed, e.g. 429), model and plan
errors, planner moves carried out without a picker call (D-094), stuck reviews and goals parked (D-092), options
withheld (repeat limit), the outcome of every action (completed, interrupted, no progress, blocked, …), average
latency per role; and at the end of each session: party, battles by outcome, maps known.

## Comparing two runs fairly

Change one thing at a time and keep the rest equal: same start (the new-game fixture, or the same checkpoint), same
call budget, same code commit and config except the variable under test. Every session records what it ran with
(code commit, `+uncommitted` if the tree was dirty, models per role, vision, config overrides, start state or
checkpoint), and `compare` prints it under the tables. Free models vary from call to call, so a single A/B is a
signal, not a proof; repeat when a decision depends on it.
