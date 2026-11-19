# Benchmark: official runs

Official runs (RUN001, RUN002, ...) are full games from the new-game state under one fixed setup each, recorded for
publishing model performance as the agent improves. A run may take several sessions (`--resume`); its name, its
counters and its spend cap carry across them.

## Milestones (checked by code, no model call; `src/pokemon_agent/benchmark.py`)

| Id | Milestone | How code knows |
|---|---|---|
| starter | Got a starter Pokémon | party has a Pokémon |
| first_wild_win | Won a wild battle | battle record (battle text) |
| first_trainer_win | Won a trainer battle | battle record |
| first_catch | Caught a Pokémon | battle record ("… was caught!") |
| party_6 | Six Pokémon in the party | party |
| level_20 / 30 / 40 / 50 | A Pokémon reached level 20 / 30 / 40 / 50 | party levels |
| parcel_received / parcel_delivered | OAK's PARCEL in the bag, then gone | bag |
| pokedex | Received the POKéDEX | game text |
| badge_* | Each of the 8 badges | game text "received the …BADGE" |
| town_* | First arrival in each town or city | Town Map location |
| hall_of_fame | Entered the HALL OF FAME | game text |

Each milestone is recorded once, with a snapshot of the run's cumulative numbers at that moment: decision, game time
(frames / 60), wall time, model calls (by role), prompt and completion tokens, cost (USD, as reported by the
provider), fallback answers, invalid replies, model errors, actions, steps, maps known, battles by outcome, party with
levels, money. A milestone checkpoint is saved with it. The model's own milestone claims (`MILESTONE:` lines) are kept
separately in the same `milestones.jsonl` and are not part of the benchmark.

## Where the numbers are

- `runs/<session>/benchmark.json`: run name, session, code commit, models per role, vision, config overrides, every
  milestone with its snapshot, and the cumulative counters at the end of the session.
- `runs/<session>/benchmark.md`: the same as one table.
- `runs/<session>/manifest.json`: label, run name, code commit, models, spend cap, start state or checkpoint.

## Results

From 2026-11-19 every run also gets a generated report (`reports/<RUN>.md`, D-096, docs/EVALUATION.md); `reports/LEADERBOARD.md` ranks the official runs whose folders still exist.

| Run | Picker | Planner | Sessions | Furthest milestone | Calls | Cost (USD) | Notes |
|---|---|---|---|---|---|---|---|
| RUN001 | anthropic/claude-haiku-5.5 (screenshot) | anthropic/claude-haiku-5.5 | 1 (`20261115-233657`) | Reached VIRIDIAN CITY (#215) | 300 | 0.157 | lost the rival battle; wandered Viridian/Route 22 after; CHARMANDER L7 |
| RUN002 | deepseek/deepseek-v4-flash (text only) | deepseek/deepseek-v4-flash | 1 (`20261116-000404`) | Won a wild battle (#264); won the rival battle (#212) | 300 | 0.080 | stuck between Route 1 and Pallet (edge bug, D-063); CHARMANDER L9 |
| RUN003 | anthropic/claude-haiku-5.5 (screenshot) | anthropic/claude-haiku-5.5 | 1 (`20261116-005322`) | **Delivered OAK's PARCEL (#648)** | 300 | 0.168 | starter #80, rival won #145, Viridian #227, parcel #575; SQUIRTLE L8 |
| RUN004 | deepseek/deepseek-v4-flash (text only) | deepseek/deepseek-v4-flash | 1 (`20261116-005333`) | none recorded | 300 | 0.045 | 190 decisions stuck on the nickname keyboard (fixed in D-065) |
| RUN005 | deepseek/deepseek-v4-flash (text only) | deepseek/deepseek-v4-flash | 1 (`20261116-084620`) | **Received OAK's PARCEL (#375)** | 300 | 0.099 | starter #127 (naming finished at once), Viridian #249, wild win #409; never found Oak at the top of the lab (D-067); CHARMANDER L5 |
| RUN006 | anthropic/claude-haiku-5.5 (screenshot) | anthropic/claude-haiku-5.5 | 1 (`20261116-085942`) | Received OAK's PARCEL (#604) | 740 | 0.500 | $0.5 cap; starter #81 (BULBASAUR), wild win #165, **Viridian #199** (fastest); lost the rival battle; 117 of 129 plans cut off at max_tokens (D-068); never found the way back south to Pallet; BULBASAUR L8 |
| RUN007 | anthropic/claude-haiku-5.5 (screenshot) | anthropic/claude-haiku-5.5 | 2 (`20261116-120635`, `20261116-145242`) | **Reached PEWTER CITY (#1615)** | 1200 | 0.772 | starter #64, Viridian #177, parcel #811, **delivered #894**, POKéDEX #913, first trainer win #1474 (Viridian Forest bug catchers, 4 trainer wins), Pewter #1615; beat the gym's JR.TRAINER but never found Brock (gym not named, D-072); 35 wild wins, 1 loss; 2 of 195 plans cut off; CHARMANDER L13. Session 2 (200 calls): stood one step below Brock at #2027 and left (D-073); CHARMANDER L14 |
| RUN008 | anthropic/claude-haiku-5.5 (screenshot) | anthropic/claude-haiku-5.5 | 9 (`20261116-153006` … `20261116-205527`) | **Reached PEWTER CITY (#1541)** | 900 | 0.580 | every session recorded; starter #115 (SQUIRTLE), lost the rival battle, Viridian #334, healed #369, parcel #383 (162 calls), ~330 decisions searching for Route 2 until the stuck review worked (D-074), delivered #944, POKéDEX #962 (502 calls; RUN007 486), Route 2 #1018, first trainer win #1155 (591 calls; RUN007 676), 3 BUG CATCHERs, Pewter #1541 (744 calls; RUN007 737); in the gym twice without seeing Brock (session 9, D-078); 9 invalid replies in 900 calls; SQUIRTLE L13 |
| RUN009 | deepseek/deepseek-v4.1-flash-1017 (screenshot) | deepseek/deepseek-v4.1-flash-1017 | 7 (`20261116-211550` … `20261116-231842`) | **Received the BOULDERBADGE (#2016)**, first run to beat Brock | 1200 | 0.516 | every segment recorded; starter #119, won the rival battle, Viridian #224, parcel #292, delivered #448, POKéDEX #466 (240 calls; RUN008 502), ~1100 decisions in Viridian Forest (D-081), poisoned blackout #1643 (D-082), Pewter #1779 (836 calls), **Brock #2016 (961 calls)**, Route 3 #2179, Route 4 and Mt. Moon #2586; WARTORTLE L19; 21 invalid replies in 1200 |
| RUN010 | inclusionai/ling-3.2-flash:free (screenshot) | nvidia/nemotron-3-ultra-550b-a55b:free | 1 (`20261118-163249`) | Won a wild battle (#309); won the rival battle (#194) | 400 | 0.000 | first all-free official run, recorded; starter #133 (83 calls, CHARMANDER), rival won #194, wild win #309; then ~950 decisions between Pallet and Route 1: the planner kept "Obtain Pokédex and Poké Balls" (from Oak) active through 10 stuck reviews and turned back at Route 1 (10,6), a few steps below Viridian (once to heal at 1/23 HP, D-092); read the Route 1 sign 32 times (D-093); 6 invalid replies in 400; CHARMANDER L7 |
| RUN011 | inclusionai/ling-3.2-flash:free (screenshot) | particle-ai/particle-1:free | 1 (`20261119-133749`) | **Received the POKéDEX (#451)** | 400 | 0.000 | all free, code 28f8026 (D-092–D-100); starter 39 calls, rival won 61, **Viridian 91** (fastest run), parcel 159, delivered 185, **POKéDEX 190 calls** (RUN009 240, RUN008 502); then Viridian ↔ Route 2 ~20 times (D-101), Route 22, training; SQUIRTLE L8. Generated report: `reports/RUN011.md` |
