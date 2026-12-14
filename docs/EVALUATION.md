# Evaluation

How runs are measured, reported and compared. Milestones are checked by code during a run
(`src/pokemon_agent/benchmark.py`); reports are generated afterwards from the recorded files only
(`src/pokemon_agent/evaluation.py`). Nothing in a report is typed by hand or taken from a model's claim.

## Commands

```bash
uv run pokemon-agent report RUN001            # reports/RUN001.md + .json (all sessions of the run)
uv run pokemon-agent report --all             # every run, plus reports/LEADERBOARD.md (official runs only)
uv run pokemon-agent compare RUN001 RUN002    # reports/compare-RUN001-vs-RUN002.md
uv run python -m pokemon_agent.tools.summarize_run runs/<session>   # short digest of one session
```

Every `pokemon-agent run` also writes its run's report when it ends.

## What counts as a run

A run is every session with the same run name (`--run-name RUN001` on the first session; `--resume` keeps the
name, counters and spend cap). Official runs are named `RUNnnn`, start from the new-game state with the single goal
"Play and beat Pokémon Blue", and are recorded. Their sessions are labelled AUTONOMOUS-NEW (the first) and
AUTONOMOUS-CHECKPOINT (resumes). Test runs (`TEST-…`), including directed-goal tests from a checkpoint
(TARGETED-AUTONOMY-TEST), are reported but never ranked.

## Progress

The **story ladder** has 24 milestones in the game's usual order: starter, first trainer win, Viridian City, OAK's
PARCEL received and delivered, POKéDEX, Pewter City, BOULDERBADGE, Cerulean City, CASCADEBADGE, Vermilion City,
THUNDERBADGE, Lavender Town, Celadon City, RAINBOWBADGE, Fuchsia City, SOULBADGE, Saffron City, MARSHBADGE, Cinnabar
Island, VOLCANOBADGE, EARTHBADGE, Indigo Plateau, Hall of Fame.

| Kind | How code knows |
|---|---|
| Starter, party size | the party read |
| Trainer and wild wins, catches | battle records built from battle text |
| OAK's PARCEL received / delivered | the bag: the item appears, then is gone |
| POKéDEX, badges, Hall of Fame | the game's own text ("received the …BADGE") |
| Towns and cities | first arrival, by the Town Map location name |

**Progress = ladder milestones reached**; "furthest" is the last one reached. Other milestones (first wild win,
first catch, six Pokémon in the party, a Pokémon at level 20/30/40/50) are reported but are not on the ladder. A
model may claim a milestone (`MILESTONE:` lines); claims are logged separately and never counted.

## Effort

At each milestone the run's cumulative numbers are saved with it, along with a checkpoint:

- model calls by role, prompt and completion tokens, and cost in USD as reported by the provider
- wall-clock time and game time
- decisions, actions and steps
- maps known, battles by outcome, party with levels, money

The report shows these per milestone and as **calls since the previous milestone** (where the effort went). It also
gives totals and rates: calls per ladder milestone, tokens per call, seconds per call, decisions and steps per call.

## Behaviour

Counted from `events.jsonl`:

- invalid-reply rate, and answers that came from a fallback model (for example after an HTTP 429)
- model and plan errors
- planner moves carried out without a picker call
- stuck reviews, goals parked, and options held back by the repeat monitor
- the outcome of every action: completed, interrupted, no progress, blocked, uncertain or rejected
- average latency per role
- at the end of each session: party, battles by outcome, maps known

## Files per session

| File | Contents |
|---|---|
| `runs/<session>/manifest.json` | label, run name, code commit (`+uncommitted` if the tree was dirty), models per role, vision, config overrides, spend cap, start state or checkpoint |
| `runs/<session>/events.jsonl` | every observation summary, model call (role, model, trigger, tokens, latency, cost), action and result |
| `runs/<session>/transcript.md` | every prompt and reply, per decision |
| `runs/<session>/benchmark.json` / `.md` | milestones with their snapshots, and the cumulative counters at the end |
| `runs/<session>/video/video.mp4` | (with `--record`) the game with a panel showing each decision and its reason |
| `checkpoints/<session>-end/` | emulator state plus agent memory, to resume the run |

## Comparing two runs fairly

Change one thing at a time and keep the rest equal: the same start (the new-game state or the same checkpoint), the
same call budget, and the same code and config apart from the variable under test. `compare` prints each run's
recorded setup under its tables so any difference is visible. Free models vary from call to call, so a single A/B
comparison is a signal, not proof. Repeat it before drawing a conclusion.
