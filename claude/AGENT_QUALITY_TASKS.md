# Task brief for Claude Code: agent understanding, role flow and belief recovery

Written 15 Nov 2026 from a read-only review of `agent.py`, `prompt.py`, `planner.py`, `state.py`, `memory.py`, `options.py`, `models.py`, `milestones.py` and the transcripts of runs `20261115-101414` and `20261115-111128`. Nothing was executed. Run `111128` predates D-040/D-041, so re-check each finding against the current code before changing it.

Three tasks, one session each, in this order. Each must leave `uv run pytest -q` green and end with `/task-report` and a D-entry in `docs/DECISIONS.md`. No new dependencies, no new RAM reads, no paid calls. Keep every change small and in the module that already owns the job (`prompt` = what models read, `planner` = plan format and triggers, `state` = what is remembered, `agent` = the loop). If a simpler design reaches the same goal, use it and report the deviation.

## Why (findings)

1. **Both roles read the same text.** `make_plan` calls the same `describe()` as `choose`. The picker gets every known map and the planner's stale SITUATION on every step (about 2,100 prompt tokens at four maps, growing with each new map). The planner gets only 8 events and 6 actions, and half of those events are `#n new plan (...)` lines. `planner.py`'s docstring still promises "a longer event journal".
2. **No durable record of progress.** `events` is capped at 50 and shown 8 at a time; `milestones` are never shown to any model. After a few hundred decisions nothing in the prompt says "starter obtained, rival beaten". The plan (900 characters, rewritten each time) is the only long-term thread, so objectives drift.
3. **Conversations are kept by their first words.** `heard_on` keeps 70 characters, events 90, and the full text leaves the prompt after 12 decisions. Instructions usually come at the end of a conversation.
4. **Beliefs live only in free plan text.** "Map 39 is Oak's lab" was written in SITUATION, shown back as "Current plan", and repeated for 10+ decisions, although the code already held the disproof: the room was fully seen, both things in it had been talked to, and the woman said "RED is out at Grandpa's lab". There is no memory of what has been ruled out, so nothing stops the same guess returning. D-041 improved the wording; the structure is unchanged.
5. **The planner cannot check itself.** It states no expected observation, so there is nothing to compare at the next plan. Reasoning is off and the reply is capped at 120 words, so the reply itself is the only place to think, and it has no slot for it.
6. **Replan triggers miss the important cases.** There is no trigger for: target reached, picker sees a contradiction, battle ended, party changed, or walking around without reaching anything new (`no_progress` only counts decisions with zero steps, so ping-pong looks like progress). The fixed "every 8 decisions" replan spends calls when nothing changed (3 of the 11 plan calls in run `111128`, which had 48 calls in total; the free quota is 50 a day).
7. **NEXT is unvalidated free text.** In run `111128` the planner wrote targets such as `GO 3 2` and `GO 3 3` that nothing checked against the map, and they stayed in the prompt after they stopped making sense. `options.resolve` already validates exactly this format for the picker.
8. **The model's prior about names is reversed.** The fixture names the player BLUE and the rival RED. Models assume the opposite, so "RED's house" and "RED is out at Grandpa's lab" are misread. Nothing tells the model who it is.
9. Small: `choose` passes `max_tokens=20`, which config always overrides (dead argument); `state.history` grows without bound; history lines carry the full option label with notes; `agent.py` imports the private `options._pick_key`; the `interpret` role is configured and never called.

## Task 1: one context builder, two views (`prompt.py`, small edits in `agent.py`, `state.py`)

Goal: each role reads what it needs, in a stable order, and the run log can say where the tokens went.

- Split `describe()` into small section functions, each returning `(name, text)` or nothing. Define two ordered lists, `CHOOSE_SECTIONS` and `PLAN_SECTIONS`; `describe(obs, state, role)` joins the sections for that role. Order: slow-changing first (who you are, story, objective, map facts), then plan, then the current screen, then the last results. The actions list stays last.
- Picker view: mode, position, location, arrival note, OBJECTIVE + PLAN + NEXT (not SITUATION) with "made N decisions ago", facts for the current map and for maps its visible doors lead to (not every map), last conversation, screen grid with signs, people and doors, last 6 actions, withheld options.
- Planner view: story so far (Task 3), objective, previous plan, map list bounded to the current map plus the 8 most recently entered in full and the rest as name only, last 20 events, last conversation in full, last 6 actions, the map sketch, nearby places, progress feedback.
- Stop writing `#n new plan (...)` into `state.events` (the plan is already shown). Keep map changes, conversations and milestones.
- History lines use a short label (add `Option.short`: the label without its note and without the parenthetical help text). Cap `state.history` at 50 like `events`.
- Log per model call the section sizes in characters and the trigger (`log.event("model_call", role=..., trigger=..., sections={name: chars})`). This is the "context breakdown" from `RELEASE_AND_EVAL_PLAN.md` §2.2.
- Remove the dead `max_tokens=20`; fix the stale docstrings in `planner.py`; export `pick_key` without the underscore.
- Tests (no ROM, no model): picker text for a state like decision 30 of run `111128` contains no `SITUATION:` and no line for a map that is neither current nor behind a visible door; planner text contains 20 events when 20 exist; section sizes are logged. Report picker prompt characters before and after for that state.

## Task 2: a plan the code can read (`planner.py`, `agent.py`, `prompt.py`, `config/models.toml`)

Goal: the plan carries a persistent objective and a checkable expectation, the picker can ask for a replan, and replans happen on events.

- Reply format, in this order (the check comes first so it shapes the rest):
  ```
  CHECK: yes / no / unknown: did the previous EXPECT happen? Name the fact that shows it.
  SITUATION: one or two sentences.
  OBJECTIVE: one line, the aim for the next stretch of play. Repeat it unchanged unless it was achieved or disproved.
  PLAN: one to three short numbered steps.
  NEXT: GO x y | TALK x y | EXPLORE up/down/left/right | EXIT x y | a short sentence if none fits
  EXPECT: one line: what should be seen or happen if this plan is right.
  ```
  Raise the word limit to about 200 and `roles.plan.max_tokens` to 700 (still a free model).
- `planner.parse(reply) -> Plan` (small dataclass: check, situation, objective, steps, next, expect, raw). Tolerant: a missing part is empty and `raw` is still shown, so a badly formatted reply degrades to today's behaviour. Store it in `AgentState` as a dict; `from_dict` must load old checkpoints that only have the `plan` string.
- Validate NEXT through `options.resolve` when it has one of the four command forms. If refused, retry once with the refusal sentence, the same pattern as `choose`. A second refusal keeps the plan and drops NEXT.
- When the NEXT target is reached (arrived at the GO cell, the TALK opened text, the EXIT changed map), the picker's view shows "NEXT reached at decision n: continue with the PLAN steps" in place of the stale NEXT. No model call for this.
- Picker to planner: the picker may add a last line `REPLAN: <up to 15 words>` when what it sees contradicts the plan or the plan is finished. Parse it like `MILESTONE:`. It triggers a plan before the next overworld decision, with reason "the picker reports: ..." (shown as a report, not a fact). Ignore it within 3 decisions of the last plan.
- Triggers in `reason_to_plan`: keep start, resume, new conversation, first visit. Add: picker REPLAN; battle ended (`in_battle` went from wild/trainer to none); party count changed; **stalled** = `progress_mark` unchanged (no new cells, maps or conversations) for 6 decisions; arrived on a different map without a step or skill of ours causing a transition (blackout or story warp). Change `PLAN_EVERY` from 8 to 20 as a backstop only.
- Optional, only if everything above is green: when a fresh plan's NEXT resolves to a legal option, execute it directly for that one decision without a `choose` call (one constant to switch it off). It saves about one call per plan. Log it as `action` with `chosen_by="plan"`.
- Tests: parse of a good reply, a reply missing parts, and an old plain-text plan; NEXT refused then accepted; each new trigger fires once and respects the rate limit; ping-pong between two cells for 6 decisions triggers "stalled"; REPLAN line parsed and not mistaken for an answer.

## Task 3: remember evidence, and remember what was ruled out (`state.py`, `prompt.py`, `planner.py`, `agent.py`)

Goal: a wrong belief meets a code-written fact that contradicts it, gets recorded as ruled out, and does not come back.

- **Who you are** (needs owner approval before building, see below): one line at the top of both views, from the fixture's metadata, not from RAM: "You play as BLUE. Your rival is RED."
- **Code-written exploration facts per map**, from the agent's own actions and remembered screens:
  - `fully seen`: no reachable walkable remembered cell has a never-seen neighbour (reuse the `seen` cells and the `open_edge` idea).
  - `talked`: appearances the `talk` skill opened text with on that map (`state.talked: map -> list`), next to `people_seen`.
  - Shown as, for example: "map 39: fully seen. Here: young woman (talked), red device on a table (talked). Nobody and nothing else is here."
- **Door and sign together**: on the door line, name a sign within 2 cells on the same row: `(13,5) not used yet; sign at (11,5) says "RED's house"`, or "sign at (11,5) not read yet: reading it tells you what this building is".
- **Keep what was said**: store up to 6 conversation texts per map at up to 300 characters (replacing the 70-character `heard_on` snippets for matching; the display may stay short). On the "new conversation" trigger the planner may add `LEARNED: <up to 20 words>`; keep the last 12 in `state.learned` with map and decision, shown to both roles as "reported" claims.
- **Notes with evidence**: the planner may add `NOTE map N: <up to 8 words> | because: "<quote>"`. Code marks the note `confirmed` only if the quote (case and spacing ignored) appears in text the code recorded for that map or for a sign beside its door; otherwise it is a `guess`. One note per map. Confirmed notes are shown to both roles; guesses only to the planner, marked "guess, no text supports it".
- **Ruled out**: when CHECK is `no`, the planner must add `RULED OUT: <up to 12 words>` (for example "map 39 is not Oak's lab: fully seen, no Oak"). Keep the last 8 in `state.ruled_out`, shown to both roles under "Already ruled out, do not retry". A `NOTE` that repeats a ruled-out label for the same map is dropped.
- **Story so far**, written by code only (so it cannot be hallucinated), max 15 lines, shown to the planner: confirmed milestones, first arrival at each named outdoor place ("#210 reached VIRIDIAN CITY"), trainer battles ended, party size changes, whole party at 0 HP.
- All new `AgentState` fields default to empty in `from_dict` so existing checkpoints load.
- Tests: the fully-seen fact for a small room; a note with a matching quote is confirmed and one without is a guess; a ruled-out label is not accepted again as a note; the door line names the sign; story lines are added once each; an old checkpoint loads.
- Check without a live run: rebuild the decision-30 moment of run `111128` (map 39, both things talked to) and run `tools/model_probe.py` on the new planner prompt, as D-041 did. Expected: CHECK `no` or a plan that leaves the building, and a RULED OUT line. This costs a few free calls; report the reply verbatim.

## Owner decisions to confirm before the affected part

- Telling the model its own and the rival's name from the fixture (Task 3, first bullet). It adds no RAM read, but it is new information in the prompt.
- Nothing else here widens the observation policy. Bag and money readers (allowed by A2, needed for the parcel) are not part of these tasks.

## Out of scope

Battle strategy and encounter reports, healing, catching, the `interpret` role, model changes, live full-game runs. After Task 3, the next live run should be a new game with `--max-actions 120 --record`, compared with run `111128` on: plan calls, decisions spent in map 39, and whether the lab is reached.
