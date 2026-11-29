# Owner brief: architecture and big decisions

A short, high-level map of the agent for the owner. Details live in `docs/DECISIONS.md` (every decision, with D-ids),
`docs/STATUS.md` (what is next), `docs/RUN_LOG.md` (every live run) and `docs/MODELS.md` (model choices).
Last updated 2026-11-15 (M07 and M08 work): a snapshot; the current overview is in `README.md` and `docs/STATUS.md`.

## How one decision works

```
observe (screen + allowed RAM reads)  ->  code notes what changed (maps, people, signs, battles, bag, story)
      |                                          |
      |                     planner (text only, called on events)  -> CHECK / OBJECTIVE / PLAN / NEXT / EXPECT
      v                                          v
legal options (what can be done here) -> picker model picks one -> skill or controller carries it out
      -> what actually happened (steps, pages read, map change, battle) -> memory, journal, evidence, milestones
```

- **Two models.** The *picker* (`roles.choose`, ling-3.2-flash with the screenshot) answers every decision with one
  option number or `GO x y` / `TALK x y`. The *planner* (`roles.plan`, nemotron-3-ultra, text only) is asked only
  when something happens (a conversation ended, a battle ended, the party or a map changed, the picker asks with
  `REPLAN:`, nothing new for 6 decisions) and writes the plan the picker reads. Both are free OpenRouter models;
  swapping them is config only (`config/models.toml`, or `--set roles.choose.model=...`).
- **Buttons only.** Every action ends in Game Boy button presses with frame budgets and reports what really
  happened. Skills (walk to a cell, talk to someone, explore a direction, take an exit) are bounded loops of single
  checked steps. Nothing writes game RAM, except `Runner.fixture_write` in clearly labelled test fixtures.
- **Human-equivalent information.** The agent sees what a player sees: the screen as text (map cells, people with
  their look, signs, doors), the Town Map location name, its own party, bag and money. It never sees warp
  destinations, event flags, off-screen NPCs, enemy hidden data or RNG (`docs/DESIGN_AMENDMENTS.md` A2, A11, A13).
  No routes or story steps are written by us; plans come from the model's own knowledge plus what it reads.
- **Code-written facts beat model memory.** Code keeps what it can prove: which maps were fully seen and who was
  talked to there, what each sign said, every conversation, the story (milestones, first arrivals, trainer battles,
  party changes), a one-line record of every battle, and evidence for milestone claims. The model's own beliefs are
  kept apart and marked: game notes (`LEARNED`, only "checked" when they quote text the game showed), `RULED OUT`
  guesses, and the plan, which is shown back as its own earlier guess.

## Goals: what the agent is trying to do (D-052, D-054)

The agent keeps its own to-do list; code never writes a goal. Every planner reply has a required section:

```
GOALS:
1. checked: Check the lab next door | no Oak inside, only aides
2. active: Explore north of town
3. open: Talk to the girl by the fence
```

One goal per line, in the order the agent means to try them. Statuses: **active** (pursued now, one at a time),
**open** (to try later), **done**, **checked** (looked, it was not there), **blocked** (the way is closed for now),
**dropped** (forget it). Goals keep their ids between plans; new ones have none.

What code adds: it keeps the list between plans, records when each status changed and the **progress level** at that
moment (a counter of code-written progress: new places, battles won, items gained or lost, "received …!" texts, party
changes). A checked or blocked goal shows "nothing has changed since" until progress is made after it, then
"changed since: #345 bag gained OAK's PARCEL: worth trying again". When the active goal is done, checked or blocked,
the next open goal in the agent's order becomes active; when none is active or open, the planner is asked to update
its goals. The plan's OBJECTIVE is the next step toward the active goal. The planner sees the whole list with its
history; the picker sees the active goal and what is checked or blocked.

## How the planner's moves reach the picker (D-060)

The planner writes its PLAN as moves (`1. TALK 6 3 take the left ball`, `2. GO 5 11 to the door`, `3. EXPLORE up`).
Code turns them into a queue and, at every decision, matches the current move to what can be done right now; the
picker reads "Planner's next move (step 2 of 3): TALK 6 3 = talk to the item ball at x 6, y 3: answer ANSWER: 6
unless what you see makes it wrong". Done moves advance the queue; when it is empty the planner is asked again. A
move onto a wall walks as close as the ground allows; remembered ways off a map's edge ("the map continues north at
x 10, 11") are listed and offered as targets when they are off screen.

## Where the agent has been (D-057)

Both models see a trail of map entries ("#15 map 0 (PALLET TOWN) -> #31 map 39 (sign at its door: "RED's house";
young woman) -> #34 map 0 -> #35 map 37 (your home; MOM)"), the maps entered most often, and names for maps built
only from what the agent saw: "your home" (the building the game started in), the sign read beside a building's
door, the people met inside. Exits are listed by their door cell. Goals can list what was tried, and the active goal
shows the maps entered and the progress made since it became active; 30 decisions without progress ask the planner
to review it.

## Official runs and statistics (D-062)

Official runs (RUN001, ...) record, for every milestone code can check by itself (starter, first wins, first catch,
six in the party, levels 20/30/40/50, the parcel, Pokédex, badges, towns, Hall of Fame), the run's numbers at that
moment: decision, game and wall time, calls and tokens per role, cost, errors, battles, party levels. Each session
writes `benchmark.json` / `benchmark.md`; results are collected in `docs/BENCHMARK.md`. Paid models run under a
spend cap that covers the whole run across resumes.

## Modules (one job each)

| Layer | Modules |
|---|---|
| Emulator | `runner` (the only PyBoy code) |
| Allowed reads | `rom_profile` (addresses, Town Map, sprites, signs, party, bag, money, ROM name tables) |
| Observation | `screen` (text, menus, HP bars), `screen_map` (cells you can see), `environment` (one `Observation`) |
| Acting | `controller` (one checked press/step/menu choice), `navigation` (walk, talk, explore skills) |
| Memory | `memory` (cells walked/seen, exits, paths), `state` (everything the agent carries; checkpointed) |
| Deciding | `options` (legal actions, answer parsing, execution), `prompt` (what each model reads), `planner`, `agent` (the loop) |
| Game facts | `battles` (battle record from battle text), `goals` (to-do list), `journey` (trail of map visits, map names), `benchmark` (official run statistics and milestones, each with a checkpoint) |
| Plumbing | `models` (API, fallbacks, spend guard), `runlog`, `recording` (video), `checkpoint`, `cli`, `tools/` |

## Big decisions so far (newest first)

- **D-072–D-074** Signs name the nearest door; people on screen say whether they were talked to; the stuck review
  restarts after progress (battle pages are not conversations). Review list: Claude Docs "Pokémon Agent — Decisions for Owner Review".

- **D-060** The planner's plan is a queue of moves handed to the picker as ready answers; walls mean "as close as
  possible"; remembered ways off a map are offered.
- **D-053, D-055** The party screen and the bag over the START menu are menus (switching, using a Potion: R15).
- **D-052, D-054** Goal system (owner's design): the agent's own to-do list in a required GOALS section (active /
  open / done / checked / blocked / dropped), with code-counted progress that tells when a checked or blocked goal is
  worth retrying. Code writes no goals.
- **D-050–D-051** Fewer calls (one-step moves in battle, no calls on fading screens); doors seen but never entered
  listed per map; only meaningful wins count as milestone evidence.

- **D-047** Unseen ground off screen is offered as a target; a failed EXPECT becomes "ruled out" when the planner
  forgets to say so; one general play rule ("go where you have not been"). Cause: the agent looped between the lab
  and RED's house because Pallet's north exit had never been on screen.
- **D-046** The planner waits until text has settled (one plan per cutscene, not per text box); game notes need a
  quote to be trusted. Cause: plans made mid-cutscene were wrong or duplicated.
- **D-048 (M07)** Bag and money readers; a code-written record of each battle; milestone claims confirmed by
  code-written evidence (battle won, item gained or lost, "received …!" text), not only party count.
- **D-049 (M08)** Catching and healing need no new skills (R13, R14 pass); quantity and price lines join their item.
- **D-042–D-045** Separate views for picker and planner; a readable plan format (CHECK / OBJECTIVE / NEXT / EXPECT);
  event-driven planning; code-written evidence (fully seen, talked, door signs, story).
- **Model rotation (2026-11-15)**: ling-3.2-flash with or without the screenshot and nemotron-super-vl all reach
  the starter; particle-1 did not (slow, rate-limited). (Since RUN006, official runs use Haiku 5.5 for both roles, picker with the screenshot.)
- **A13** Town Map location names, people's appearance labels and sign positions are allowed (what a player sees).
- **No names from us**: the agent is never told it is BLUE or that RED is the rival; it learns that from dialogue.

## Milestones

| Milestone | State |
|---|---|
| M00–M05 runner, observation, controller, agent loop, navigation, building-to-building test | done |
| M06 broad goal, starter, milestone checkpoints | done (GATE-STARTER) |
| M07 battles, NPCs, resource readers, first win, Oak's parcel | **passed 2026-11-16**: first wins (rival, wild), OAK's PARCEL found at the Viridian Mart, delivered, POKéDEX received (`runs/20261116-004058`) |
| M08 catch, heal, nested interruptions | heal at a Center **live** (RUN007, RUN008 #369); catch (R13), Potion from the menu (R15), switching work offline; Mart buying and catching not yet live |
| M09 Brock | RUN007 reached Pewter, beat the gym's trainer and stood one step below Brock (#2027), then left; D-073 tags people never talked to |

## How to check things yourself

- Tests: `uv run pytest -q` (no ROM, ~1 s) and `uv run pytest -q -m rom` (ROM regression set R01–R15, ~1 min).
- A run: `uv run pokemon-agent run --max-actions 600 --max-calls 200 --record --verbose`; resume with
  `--resume checkpoints/<run>-<tag>`. Summary: `uv run python -m pokemon_agent.tools.summarize_run runs/<run>`.
- Every run writes `runs/<id>/transcript.md` (each prompt and reply), `events.jsonl`, `milestones.jsonl` and a video.
