# Models: roles, prompts, current use

The code never names a model. It asks for a **role**; `config/models.toml` maps each role to a model
(plus fallbacks). All models are OpenRouter `:free` models; any paid model is refused in code while
`max_spend_usd = 0`. Free limits (account has $10 credit since 2026-11-14): 1,000 requests/day,
20/min (we pace at 18/min).

| Role | Purpose | Model now (fallbacks) | Used today? |
|---|---|---|---|
| `choose` | Every agent decision: read the screenshot + text summary, pick one action from a numbered list of legal actions. Short reply: one sentence of reasoning, `ANSWER: n`, optional `MILESTONE: …`. | `nvidia/nemotron-3.5-super-vl:free` (gemma-4-31b, gemma-4-26b) — vision, reasoning **off**, max 150 tokens | **Yes — the only role the agent calls.** ~1 call per decision. |
| `plan` | Strategic replanning (spec §7 step 4: contradiction, repeated no-progress, new objective). Rare, longer answers. | `nvidia/nemotron-3-ultra-550b-a55b:free` (super-vl) — text only, max 2000 tokens | No. Configured, not wired in yet. |
| `interpret` | Fallback reader for screens the tile decoder can't classify (A1), image → facts. | `nvidia/nemotron-3.5-super-vl:free` (gemma-4-31b) | No. Every screen so far is decoded from the tile buffer. |

## What one `choose` request contains

1. **System message** (same every turn, goal filled in): see `agent.system_prompt`.
2. **User message**: a text part plus the current screenshot (PNG, 160×144) when the role has `vision = true`:
   - `Mode` (overworld / dialogue / choice / menu / …) and `Position` (opaque map id, x, y, facing).
   - `Known map`: ASCII of cells the agent has walked on this map (`@` you, `.` walked, `?` unexplored edge, `W` exit, `#` failed move).
   - On-screen text (dialogue box, menu options) decoded from the tile buffer.
   - Last 6 actions with their results; options withheld by the progress monitor, with the reason.
   - Numbered **legal actions**: multi-step skills (`explore <dir>`, `take known exit …`) and single inputs.
3. Reply is parsed for `ANSWER: n` only; anything else is a malformed reply (one retry, then a safe wait).

Real examples, sent to 11 free models, with what each pick actually did in the game:
[`docs/model_probe/2026-11-14/report.md`](model_probe/2026-11-14/report.md).
Rerun with `uv run python -m pokemon_agent.tools.model_probe --models <ids> --out <dir>`.
Full per-decision prompts and replies of any run: `runs/<id>/transcript.md`.

## Probe results 2026-11-14 (`choose` prompt, 3 situations × 2 tries, all $0)

What a good pick is, checked by executing the options offline: **bedroom** → `explore up` (finds the stairs);
**downstairs** → `explore down` (walks out of the front door); **outside** → `explore right` (enters the next
house, map 39). Picks that went back into the house or wasted the turn count as bad.

| Model | Image | Bedroom | Downstairs | Outside | Notes |
|---|---|---|---|---|---|
| `nvidia/nemotron-3-ultra-550b-a55b:free` | no (text-only) | 2/2 | 2/2 | 0/2 | Best by far, and it doesn't see the screen. Uses the ASCII map ("find an exit (W)"). |
| `nvidia/nemotron-3.5-super-vl:free` (**current `choose`**) | yes | 0/2 | 0/2 | 0/2 | Misreads the screenshot ("door to the left"); picks single steps. Claimed `MILESTONE: Left the house` on turn 1. |
| `inclusionai/ling-3.2-flash:free` | yes | 0/2 | 1/2 | 0/2 | Also "door to the left". Called the downstairs room "a Pokémon Center". |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | yes | 1/2 | 0/2 | 0/2 | Spurious MILESTONE claims. |
| `nvidia/nemotron-3.5-lightning:free` | no | 1/2 | 0/2 | 0/2 | |
| `particle-ai/particle-1:free` | yes | 0/2 | 0/2 | 0/2 | Always single steps. |
| `dots-studio/dots-3-note-preview:free` | yes | — | — | 0/2 | HTTP 400 on 4 of 6 calls; one reply without ANSWER. |
| `google/gemma-4-31b-it:free`, `gemma-4-26b-a4b-it:free` | yes | — | — | — | HTTP 429 every call (upstream limit). **These are our current fallbacks, so in practice there is no working fallback.** |
| `thinkingmachines/inkling-2-small:free` | yes | — | — | — | HTTP 403: "only available on agentic harnesses". |
| `baidu/ernie-5.5-flash-preview:free` | no | — | — | — | HTTP 400: reasoning can't be disabled (our `choose` turns it off). |

What the replies show about **the prompt** (not just the models):
- **Outside: no model made a good pick (0 of 13 valid picks).** Most replies say "I need to leave the house", though the player
  is already outdoors. Nothing in the text says so: the history reads `explore down -> scene_transition`, with no
  "you are now on a new map 0, outside". The explore options don't say that `up` leads straight back through the
  door you just used.
- `(1 untried edges facing up)` on a 1-cell known map carries no information, yet it's the only fact on the explore options.
- Vision models trust their (often wrong) reading of the screenshot over the text. The text-only model followed the map/option facts.
- The system prompt invites `MILESTONE:` claims; weak models attach one to almost every reply (verification catches it, but it is noise).

Harness issue found: a single `step` right after a warp returns `input_ignored` (the game ignores input ~24 frames;
the skills retry once, plain `step` does not), so every "step …" pick in the downstairs/outside situations wasted a decision.

## Episode comparison 2026-11-14 (after D-022: memory, planner, GO x y)

Same task as M05 ("Leave the house and enter a different building"), from `newgame.state`, 30 decisions,
planner = `nemotron-3.5-super-vl` with vision, only the `choose` model differs. All $0.

| `choose` model | Entered another building at | Notes | Run |
|---|---|---|---|
| `inclusionai/ling-3.2-flash:free` | decision **15** | 11 map changes, 502 steps; then said "goal already achieved" and idled | `runs/20261114-213704` |
| same, recorded (with later fixes) | decision **21** | lost 5 decisions on `GO 5 5` (its own front door; now refused with an explanation) | `runs/20261114-220753` (video) |
| `nvidia/nemotron-3.5-super-vl:free` (old choose) | never | never left the bedroom: saw a "door" at (1,6) that isn't there, repeated `GO 1 6` while standing on it (40 invalid replies) | `runs/20261114-213345` |
| `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` | never | never left the bedroom (0 map changes) | `runs/20261114-221733` |
| baseline before D-022: super-vl, M05 attempt 5 | decision 43 | | `runs/20261114-195720` |

`choose` is now ling (fallbacks super-vl, nano-omni). Biggest remaining weakness: **perception**. Even the vision
planner calls the downstairs room "outside your house" and records a non-existent door in its map notes; free vision
models misread Game Boy rooms. Probe v2 with prompts and replies: `docs/model_probe/2026-11-14-v2/report.md`.

## Model rotation for situational awareness (from 2026-11-15)
One new-game run per variant, same start, `--max-actions 100 --max-calls 48 --record --verbose`, only the `--set` lines differ (recorded in the run manifest as `config_overrides`). The planner stays `nemotron-3-ultra` (text only, no fallback since D-041) in all of them so the picker is what varies; a run where `summarize_run` shows many `plan_error`s (ultra overloaded) should be repeated, not compared. `summarize_run` shows which model answered each role and every fallback with its reason (ultra was silently replaced by super-vl for 10 of 11 plans in `runs/20261115-111128`).

| Run | choose model | screenshot | extra `--set` |
|---|---|---|---|
| A (baseline) | inclusionai/ling-3.2-flash:free | yes | none |
| B (screenshot test) | inclusionai/ling-3.2-flash:free | **no** (text grid only) | `--set roles.choose.vision=false` |
| C | nvidia/nemotron-3.5-super-vl:free | yes | `--set roles.choose.model=nvidia/nemotron-3.5-super-vl:free` |
| D | particle-ai/particle-1:free | yes | `--set roles.choose.model=particle-ai/particle-1:free` |

A vs B answers "how much does the picker rely on the screenshot". Compare per run (by reading the transcript, no extra calls): did it leave the house; entries into the rival's house (map 39) after hearing "RED is out at Grandpa's lab"; signs read; reached the north edge / Oak's cutscene (map 12 or the lab, map 40); steps and frames; invalid replies; share of calls answered by fallbacks.
Results (2026-11-15, all new games, 48 calls, planner nemotron-3-ultra; B–D and A2 after D-045):

| Run | dir | picker answered by | starter (decision) | first in lab | map 39 visits | invalid replies | plan calls (after a conversation) |
|---|---|---|---|---|---|---|---|
| A | `20261115-192856` | ling-flash 27, super-vl 3 (429) | CHARMANDER #71 (wanted Squirtle) | #38 | 0 | 0 | 18 (13) |
| A2 | `20261115-201315` | ling-flash 28, super-vl 3 (429) | SQUIRTLE #76 | #31 | 0 | 0 | 17 (12) |
| B no image | `20261115-194858` | ling-flash 32 | SQUIRTLE #80 | #41 | 0 | 0 | 16 (12) |
| C | `20261115-195440` | super-vl 31 | BULBASAUR #76 | #40 | 0 | 0 | 17 (13) |
| D | `20261115-200038` | particle-1 23, super-vl 12 (429) | none (54 actions) | #26, before Oak, left again | 2 | 4 (GO off the map or to unseen cells) | 13 (7) |

Findings: on this stretch ling-flash, with or without the screenshot, and super-vl do equally well; the screenshot adds nothing measurable for ling-flash (B ≈ A). particle-1 is slow (often 12–17 s), rate-limited and guesses buildings ("the lab is likely the large building to the south"). Keep ling-flash with the screenshot; `vision=false` is a valid cheaper option. Owner's note: particle-1's "the lab is likely the large building" is good visual reasoning (labs are the biggest building); worth another look once it is not rate-limited. The planner, not the picker, is now the main cost (16–18 of 48 calls) and the main source of wrong beliefs: its LEARNED notes included "Middle Poké Ball (7,3) contains Bulbasaur…" (C, written 3×) and "Interacting with the Poké Balls … does not select the starter" (A2), both wrong.
Then, if the planner is the weak link: E = `--set roles.plan.model=particle-ai/particle-1:free`.
