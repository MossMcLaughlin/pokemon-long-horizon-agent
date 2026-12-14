# Technical overview

This document explains what the project measures, how the harness works, and how it was built. For the short
version, see the [README](../README.md).

**Contents:** [1. Problem](#1-the-problem) · [2. Benchmark](#2-the-benchmark) · [3. Harness](#3-the-harness) ·
[4. A decision](#4-what-one-decision-looks-like) · [5. Evaluation method](#5-evaluation-method) ·
[6. Engineering process](#6-engineering-process) · [7. Lessons](#7-lessons-and-hard-problems) ·
[8. Results](#8-results) · [9. Limitations and next steps](#9-limitations-and-next-steps)

---

## 1. The problem

Most agent benchmarks finish in minutes: a web task, a coding issue, a short tool-use episode. Real deployments
increasingly ask agents to work for hours, keep a coherent goal, remember what they learned, and recover from their
own mistakes. Those abilities are hard to measure, because long tasks are expensive to run and their outcomes are
hard to verify.

Pokémon Blue makes a practical test bed for this:

- **It is long.** Finishing the game takes thousands of decisions. Mistakes compound: a wrong belief early on
  can waste hundreds of calls before anything contradicts it.
- **Progress is verifiable.** The game's story moves through clear, ordered events (badges, towns, key items),
  and code can check each one from the game state, without trusting the agent's account.
- **It needs many skills.** Spatial exploration and memory, reading dialogue, menus, turn-based combat, managing
  resources, and recovering after a defeat.
- **It is cheap to run and reproducible.** The emulator is deterministic, any moment can be saved, and nothing
  needs a GPU.

The project asks one question: **how far can small, fast, low-cost models get on a task this long when a good
harness does the work they are weak at?** The harness is the product. No model is trained or fine-tuned.

## 2. The benchmark

### 2.1 Task

The agent starts from a fixed new-game save state and gets a single instruction: *"Play and beat Pokémon Blue."*
It gets no route, no walkthrough, no story steps and no intermediate goals. Pretrained models already know a fair
amount about Pokémon; the run manifest states this openly (knowledge tier K1) instead of pretending it can be
removed.

### 2.2 Progress: the story ladder

Progress is scored against **24 milestones** in the game's usual order:

| # | Milestone | # | Milestone | # | Milestone |
|---|---|---|---|---|---|
| 1 | Starter Pokémon | 9 | Cerulean City | 17 | SOULBADGE |
| 2 | First trainer win | 10 | CASCADEBADGE | 18 | Saffron City |
| 3 | Viridian City | 11 | Vermilion City | 19 | MARSHBADGE |
| 4 | OAK's PARCEL received | 12 | THUNDERBADGE | 20 | Cinnabar Island |
| 5 | OAK's PARCEL delivered | 13 | Lavender Town | 21 | VOLCANOBADGE |
| 6 | POKéDEX | 14 | Celadon City | 22 | EARTHBADGE |
| 7 | Pewter City | 15 | RAINBOWBADGE | 23 | Indigo Plateau |
| 8 | BOULDERBADGE | 16 | Fuchsia City | 24 | Hall of Fame |

Code checks every milestone, without a model call, from player-visible state and the game's own text: the party
has a Pokémon, the bag holds OAK's PARCEL and later no longer does, the game printed "received the BOULDERBADGE",
the Town Map names a new town. Models may *claim* milestones, and those claims are logged, but they are never
counted. Other milestones (first wild win, first catch, a full party of six, levels 20/30/40/50) are recorded and
reported but are not on the ladder.

### 2.3 Effort: what progress cost

When a milestone is reached, the run's cumulative counters are saved with it: model calls by role, prompt and
completion tokens, cost in USD as reported by the provider, wall-clock time, in-game time, decisions, steps, maps
known, battles by outcome and party levels. From these the report derives:

- **Calls since the previous milestone**: where the effort went, segment by segment.
- **Efficiency rates**: calls per ladder milestone, tokens per call, decisions per call, steps per call, seconds
  per call.

### 2.4 Behaviour: why it went that way

Counted from the event log:

- Invalid-reply rate, and answers that came from a fallback model.
- Planner moves carried out without a picker call.
- Stalls, stuck reviews, parked goals, and options held back by the repeat monitor.
- The outcome of every action: completed, interrupted, no progress, blocked, uncertain or rejected.
- Average latency per role, and battles won, lost, caught and fled.

### 2.5 Run types and fairness

| Label | Meaning |
|---|---|
| AUTONOMOUS-NEW | official run from the new-game state, single goal |
| AUTONOMOUS-CHECKPOINT | continuation of a run from its own checkpoint |
| TARGETED-AUTONOMY-TEST | a directed goal from a checkpoint (the only kind allowed a goal other than the main one) |
| INSTRUMENTED-FIXTURE | setup scripts, such as creating the new-game state |

Official runs are named `RUNnnn`; tests (`TEST-…`) are reported but never ranked. For a comparison to count, only
one thing may change: same start state, same call budget, same code and config except the variable under test.
`compare` prints each run's recorded setup under its tables so differences show. Free models answer differently
from one call to the next, so a single A/B comparison is treated as a signal, not as proof.

## 3. The harness

### 3.1 Layers

```
runner        the only code that touches the emulator: press, release, tick, read, save, load
  ↓
observation   rom_profile (allowed reads only) · screen (tile-buffer decoder) · screen_map · environment
  ↓
controller    one bounded action → a truthful result
  ↓
skills        navigation: walk to a cell, talk to someone, explore a direction, take a known exit
  ↓
agent         state + memory + goals → options → planner / picker → validate → execute → record
  ↓
models        role-based adapters (OpenAI-compatible API), spend guard, pacing, fallbacks
  ↓
evaluation    benchmark milestones during the run; reports, comparisons and leaderboard afterwards
```

Each module has one job and a short "never does" list. The controller never makes strategy decisions, the skills
never send raw inputs, and evaluation never feeds anything back to the live agent.

### 3.2 Observation policy

The rule is **human-equivalent information**: the agent may read what a player could see, and nothing else.

| Allowed (read-only) | Denied |
|---|---|
| Rendered screen and the on-screen tile buffer (text, menus, cursor) | Collision data and walkability of unseen cells |
| Map id (an opaque number), x, y, facing | Warp destinations, map connections |
| In battle: none / wild / trainer | Off-screen characters, hidden sprites |
| Party, bag and money (what the menus show) | Story and event flags |
| Town Map name of the current place, and nearby places on the Town Map | Enemy hidden stats, movesets, rosters |
| Visible sprites' appearance and position; sign positions on screen | RNG, text that hasn't been printed yet |
| Pokédex caught marks | Seen marks |

All addresses are read through one table (`rom_profile`) that is checked against the ROM's hash at startup.
Widening the list needs an explicit, dated amendment by the author. A post-run verifier may read more, but it never feeds
gameplay.

### 3.3 Perception without a vision model

In Gen 1 games the font sits at fixed tile ids, so the 20×18 tile buffer behind the screen decodes to *exact*
text, including the ▶ menu cursor and the ▼ "more text" prompt. Every dialogue page, menu and battle screen is read
this way at no model cost. The visible map becomes a labelled grid:

```
       33 34 35 36 37 38 39
y   6:  #  #  #  #  P  .  .
y   7:  #  #  #  #  @  .  .
y   8:  #  #  #  #  #  #  #
```

(`@` you, `.` walkable, `,` tall grass, `#` blocked, `D` door or exit, `S` sign, `P` person.) The screenshot can
also be attached for the picker. Early probes found that small vision models often misread Game Boy rooms (doors
that don't exist, the wrong room type) and trusted the image over correct text. The text grid became the main
input, and the screenshot is optional.

### 3.4 Controller: bounded actions, truthful results

Every action has frame and press budgets and returns two separate things:

- **Termination**: why the controller stopped (completed, interrupted, no_progress, budget_exhausted, uncertain,
  rejected).
- **Outcomes**: what happened in the game (position_changed, turn_only, scene_transition, battle_started,
  page_advanced, dialogue_closed, …).

For example, `interrupted: battle_started` during a walk is a correct result, not an error. One failed step never
marks a permanent wall. A menu option is confirmed only when the cursor is verified on the target; otherwise the
result is `uncertain`. Every state carries an `(epoch, step)` reference, and the epoch goes up on every restore, so
an action decided against an old state is rejected without pressing anything.

### 3.5 Skills and the legal-action menu

The picker never chooses from all eight buttons in the abstract. Code builds a numbered list of actions that make
sense *right now*, each with a short factual note:

- **Overworld:** talk to a visible person or sign, `GO x y` to any visible cell, explore a direction, take a known
  exit ("leads to map 35: 61 cells already walked"), and single steps or button presses as a last resort.
- **Dialogue, menus, choices:** advance, or select a visible option.
- **Battles:** moves with their PP, switch, items, run.

Skills such as walking a BFS route over cells already proven walkable, or exploring toward unseen ground, are
loops of checked single steps, so one model call can cover dozens of tiles. If a wild battle interrupts a walk,
the walk resumes after the battle without another call.

### 3.6 Two model roles

| Role | When it runs | What it writes |
|---|---|---|
| **Planner** (`plan`) | Only when something changes: start or resume, new map, a conversation ended, a trainer battle ended, an item was received, the party changed, the picker asks for a replan, no active goal, or "nothing new reached for N decisions". There is also a rare backstop timer. | `CHECK` (did my last expectation happen?), `SITUATION`, `OBJECTIVE`, `PLAN`, `NEXT`, `EXPECT`, its own `GOALS` list, and optional `LEARNED` / `RULED OUT` notes |
| **Picker** (`choose`) | Once per decision | One sentence of reasoning, then `ANSWER: n` (or `GO x y`, `TALK x y`), and optionally `REPLAN: <why>` |

The two roles read different views of the same state. The picker gets the local picture (screen, current plan
step, nearby maps, last actions). The planner gets the long view (story so far, goal history, wider map, a longer
event journal). Context is ordered with slow-changing sections first, and the size of each section is logged per
call, so token growth can be traced to its source.

The plan's `NEXT` move is checked by the same validator as the picker's answers. If it resolves to a legal action,
it is carried out directly, which saves a picker call.

### 3.7 Memory: facts in code, beliefs in the model

The central design choice is to **keep what code can prove apart from what the model believes**.

**Written by code (trusted):**

- Spatial memory per map: cells walked, moves blocked in each direction, exits taken and where they led.
- People and signs seen, and who has been talked to.
- Every conversation, in full and in order.
- Battle records, the bag and party over time.
- A code-written "story so far": milestones, first arrival in each town, trainer battles, party changes.
- "Fully seen" facts for small rooms.
- Where a blackout returns the party (the last Center whose nurse healed it).

**Written by the model (marked):**

- Game notes. A note counts as *checked* only if it quotes text the game actually showed.
- Its goal list.
- A **ruled-out list**: guesses that were disproved and must not be retried.

Code adds the status history of each goal and the progress made since it changed. A goal that is blocked or
"looked, not there" shows "nothing has changed since" until real progress happens, then "worth trying again".

This came from a concrete failure. An early agent decided the house next door was Oak's lab and kept returning to
it for many decisions, although code already held the disproof: the room was fully seen, everyone in it had been
talked to, and one of them said where Oak was. With the code-written facts in front of it, a `CHECK: no` answer,
and a ruled-out list that persists, the agent can see such a mistake and move on.

### 3.8 Getting unstuck

Long runs fail mostly by going in circles, not by crashing. Several layers deal with that:

- A **repeat monitor** holds back an option that has failed repeatedly in the same situation, and says why.
- **Stall detection** counts decisions since anything new was reached (a cell, a map or a conversation), so
  walking back and forth doesn't count as progress.
- **Stuck reviews** ask the planner to look at the situation again. A goal that fails three reviews is **parked**
  and comes back only when related progress happens.
- **Screen-stuck detection** catches menus, naming screens or prompts that keep coming back.
- **Blackout handling** tells the planner where the party wakes up and treats the old route as invalid.

### 3.9 Cost and reliability controls

- **Spend guard:** paid models are refused in code while `max_spend_usd = 0`.
- **Limits and pacing:** per-run call caps; requests paced under the provider's per-minute limit.
- **Daily quota:** the provider's daily free-call quota is checked.
- **Fallbacks:** ordered fallback models per role, with exponential back-off on HTTP 429. A network retry never
  repeats a game action.
- **Bad replies:** a malformed reply gets one corrective retry with the reason it was refused, then a safe default.
- **Clean stops:** a `STOP` file ends a run cleanly between decisions, with its end checkpoint and video.

### 3.10 Runs, checkpoints and recordings

A checkpoint is a folder with the emulator state and the agent's memory, goals and counters. It is written at a
safe action boundary and never overwrites the last good one. Each session writes:

- `manifest.json`: label, code commit, models per role, config overrides, start state
- `events.jsonl`: every observation summary, model call (role, model, trigger, tokens, latency, cost), action and result
- `transcript.md`: every prompt and reply, per decision
- `benchmark.json`: milestones with their cumulative snapshots
- `video/video.mp4` (optional): 720p game footage with a side panel showing each decision and its reason

Model thinking time doesn't advance the game, so each decision appears in the video as a held frame with its
reasoning. Replays are compact and easy to follow.

## 4. What one decision looks like

A shortened example of the picker's input, from a late-game session (Route 25):

```
Mode: overworld
Position: map 36, x 37, y 7, facing right
Location (as the Town Map names it): ROUTE 25 (outdoors)
Your party (6 of 6 places): WARTORTLE L31 HP 58/93 OK; moves: TACKLE, BITE, BUBBLE, WATER GUN 1pp ...
Your goals:
- active: Explore Route 24 and Route 25 north of Cerulean City | tried: GO 10 11 (walled); ...
Your game notes (each backed by text you read in the game):
- Misty is the Cerulean Gym Leader who uses water Pokémon; grass or electric moves beat her
Already ruled out, do not retry:
- east pocket x38-39 leads onward (#10160)
Plan (from the planner, 2 decisions ago):
OBJECTIVE: Get out of this pocket and find the way to Bill's house via the open west side of Route 25.
Screen: [grid as in 3.3]
Recent actions:
#10159 go to x 38, y 7 -> known_blocked_step
#10161 go to x -1, y 6 -> unreachable
Actions:
1. talk to the trainer (woman) at x 37, y 6
2. go to x -1, y 6 (off screen: the way off this map to the west, seen before)
3. take known exit at x 0, y 8 going left (leads to map 35)
4. GO x y: walk straight to a cell you can see
...
```

Reply: one sentence of reasoning and `ANSWER: 2`. Code then carries out the action, records the result
(`unreachable`), and because several decisions in a row passed without movement, it calls the planner before the
next decision.

## 5. Evaluation method

Evaluation is built in tiers, cheapest first, because the free-model daily quota and rate limits are the binding
constraint:

| Tier | What | Model calls |
|---|---|---|
| T0 | Unit tests and ROM regression tests from saved states | none |
| T1 | Offline decision probes: saved prompts replayed against candidate models | tens per model |
| T2 | Scenario segments: a fixed checkpoint, a code-checked target, a call budget, repeated trials | tens to hundreds |
| T3 | Official full runs from a new game | thousands |

Tooling:

- `pokemon-agent report <RUN>` combines every session of a run into one report.
- `report --all` writes a leaderboard of official runs.
- `compare A B` writes a side-by-side comparison, with each run's recorded setup underneath.
- Every report is generated from recorded files only. Nothing in a table is typed by hand.

Planned ablations: model per role, screenshot on vs off, planner context variants, memory sections on vs off, how
long deterministic recovery runs before a model is called, and the effect of the ruled-out list.

## 6. Engineering process

- **Spec first.** A staged design (charter, requirements, runtime, perception, controller, agent and memory,
  skills, evaluation, build order) was written and reviewed before any code. Later changes were made as dated
  amendments, each tied to evidence from a test or a recorded run.
- **Invariants that are never broken:** only the runner touches the emulator; buttons only; reads only within the
  observation policy; every action is bounded and reports what really happened; one main goal; models swappable
  by config.
- **Fix at the cause.** Timing bugs were never "fixed" with extra A presses or longer timeouts. Each one was traced
  to the game's real behaviour (input ignored for a few frames after a warp, a cursor not yet accepting input,
  the blinking prompt arrow) and pinned down by a test.
- **Regression tests from real states.** Known failure modes became named tests that drive the real game from
  saved states: stairs transitions, turning vs moving, multi-page dialogue, YES/NO prompts, the naming keyboard,
  a mixed walk-and-talk cutscene.
- **AI-assisted development.** The author designed and directed the project; implementation was done with Claude
  Code in small, single-session tasks under the invariants above. Each task ends with tests run, a short report
  and a commit. Widening the observation policy, spending money, destructive actions and new heavy dependencies
  need the author's approval first.

## 7. Lessons and hard problems

These are the ideas that most shaped the design.

- **The harness matters more than the model, up to a point.** Most early failures were harness failures, not
  reasoning failures: a turn mistaken for a blocked move, a dialogue page skipped, a door the agent could not tell
  apart from a wall. Each harness fix helped every model at once.
- **Small models trust images over text.** Given a screenshot and a correct text description, small vision models
  often followed their own misreading of the picture. Exact decoded text and an explicit grid were more reliable,
  and cheaper.
- **Wrong beliefs need structure, not better wording.** Prompt changes alone did not stop a disproved guess from
  coming back. Putting code-written facts next to the guess, a required self-check against the last expectation,
  and a persistent ruled-out list did.
- **Movement is not progress.** Walking back and forth looked like progress to a counter of zero-step decisions.
  Measuring *new* cells, maps and conversations caught it.
- **Replan on events, not on a timer.** Fixed-interval replanning spent calls when nothing had changed and missed
  the moments that mattered (a battle ending, an item received, a contradiction).
- **One-off fixes pile up.** Loops appeared in many forms: a YES/NO prompt answered the same way forever, an
  impossible switch, walking between two cells. The next step is one general loop detector instead of a patch per
  case.
- **Free models are a moving target.** Free endpoints get rate-limited, slow down or are withdrawn without warning.
  Fallbacks, back-off and recording which model actually answered each call turned out to be essential for honest
  results.

## 8. Results

_To be published._ Planned content:

- Leaderboard of official runs: furthest milestone, ladder count, calls, tokens, cost, wall time.
- Progress curves: ladder milestones against cumulative model calls, by model and by harness version.
- "Where calls go": calls per milestone segment, and the share lost to loops, stalls and rate limits.
- Model comparison on fixed scenarios: success rate within a call budget against cost.
- Ablation results (section 5).

## 9. Limitations and next steps

- **Knowledge can't be controlled.** Pretrained models have read about Pokémon. The benchmark controls what the
  agent may *observe*, not what it *knows*, and says so.
- **Variance.** Model sampling and provider behaviour make single runs noisy. Repeated scenario trials (T2) are
  the planned answer.
- **Harness version.** A long run that spans harness changes measures the development process, not one fixed
  harness. Frozen harness versions for official runs are planned.
- **Coverage.** Later-game mechanics (strength boulders, dark caves, spinning floors, the Safari Zone) are not yet
  handled or tested.
- **Next:** a scenario benchmark suite at known hard spots, a general loop detector, wider model comparisons
  including locally served open-weights models, and the later-game mechanics.
