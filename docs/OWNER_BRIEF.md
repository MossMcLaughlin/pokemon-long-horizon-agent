# Owner brief: architecture and big decisions

A short, high-level map of the agent for the owner. Details live in `docs/DECISIONS.md` (every decision, with D-ids),
`docs/STATUS.md` (what is next), `docs/RUN_LOG.md` (every live run) and `docs/MODELS.md` (model choices).
Last updated 2026-11-15 (M07 and M08 work).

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

## Goals: what the agent is trying to do (D-052)

The agent keeps a to-do list. Code starts it with one generic goal, **[0] Explore** (go where you have not been,
talk to people), which is active whenever nothing else is. The planner adds goals when it learns of something to do
and marks them as it goes:

| Planner line | Meaning | Example |
|---|---|---|
| `GOAL: <task> \| because: "<quote>"` | a new lead | `GOAL: Find Prof. Oak \| because: "PROF.OAK, next door, is looking for you"` |
| `ACTIVE: <id>` | the goal pursued now (one at a time) | `ACTIVE: 1` |
| `CHECKED: <id> <found>` | looked, it was not there | `CHECKED: 1 Oak's lab: Oak is not there` |
| `BLOCKED: <id> <why>` | the way is closed for now | `BLOCKED: 2 an old man lies on the road` |
| `DONE: <id>` | achieved | `DONE: 1` |

Code records the decision and a **progress level** when a goal is checked or blocked. Progress is counted by code:
every new story line or piece of evidence (a new place reached, a battle won, an item gained or lost, a "received …!"
text). While nothing has changed, the goal is shown as "do not retry yet"; once something has, it shows what changed
("changed since: #345 bag gained OAK's PARCEL: worth trying again"). When the active goal is checked, blocked or done,
the next open goal (or Explore) becomes active. The plan's OBJECTIVE is the next step toward the active goal. The
planner sees the whole list; the picker sees the active goal and what is checked or blocked.

## Modules (one job each)

| Layer | Modules |
|---|---|
| Emulator | `runner` (the only PyBoy code) |
| Allowed reads | `rom_profile` (addresses, Town Map, sprites, signs, party, bag, money, ROM name tables) |
| Observation | `screen` (text, menus, HP bars), `screen_map` (cells you can see), `environment` (one `Observation`) |
| Acting | `controller` (one checked press/step/menu choice), `navigation` (walk, talk, explore skills) |
| Memory | `memory` (cells walked/seen, exits, paths), `state` (everything the agent carries; checkpointed) |
| Deciding | `options` (legal actions, answer parsing, execution), `prompt` (what each model reads), `planner`, `agent` (the loop) |
| Game facts | `battles` (battle record from battle text), `milestones` (claims + evidence + checkpoints), `goals` (to-do list) |
| Plumbing | `models` (API, fallbacks, spend guard), `runlog`, `recording` (video), `checkpoint`, `cli`, `tools/` |

## Big decisions so far (newest first)

- **D-052** Goal system (owner's design): a to-do list with active / open / checked / blocked / done goals, an
  always-present Explore goal, and code-counted progress that tells when a checked or blocked goal is worth retrying.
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
  the starter; particle-1 did not (slow, rate-limited). Picker stays ling-flash + screenshot.
- **A13** Town Map location names, people's appearance labels and sign positions are allowed (what a player sees).
- **No names from us**: the agent is never told it is BLUE or that RED is the rival; it learns that from dialogue.

## Milestones

| Milestone | State |
|---|---|
| M00–M05 runner, observation, controller, agent loop, navigation, building-to-building test | done |
| M06 broad goal, starter, milestone checkpoints | done (GATE-STARTER) |
| M07 battles, NPCs, resource readers, first win, Oak's parcel | readers, battle records and evidence done; live parcel check: see STATUS |
| M08 catch, heal, nested interruptions | catch (R13) and heal (R14) work through existing options; shop quantity chooser not yet tested |
| M09 Brock | see STATUS |

## How to check things yourself

- Tests: `uv run pytest -q` (no ROM, ~1 s) and `uv run pytest -q -m rom` (ROM regression set R01–R14, ~1 min).
- A run: `uv run pokemon-agent run --max-actions 600 --max-calls 200 --record --verbose`; resume with
  `--resume checkpoints/<run>-<tag>`. Summary: `uv run python -m pokemon_agent.tools.summarize_run runs/<run>`.
- Every run writes `runs/<id>/transcript.md` (each prompt and reply), `events.jsonl`, `milestones.jsonl` and a video.
