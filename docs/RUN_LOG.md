# Live run log

Every live (model-driven) run, in order, with what we learned. Run folders are in `runs/` (git-ignored):
each has `manifest.json`, `transcript.md`, `events.jsonl`, `summary.json`, and `video/video.mp4` when recorded.
Summaries: `uv run python -m pokemon_agent.tools.summarize_run runs/<id>`.

## M05 attempt 1 — `runs/20261114-131106` (2026-11-14)
- Setup: TARGETED-AUTONOMY-TEST, goal "Leave the house and enter a different building", from `newgame.state`; choose = nemotron-3.5-super-vl:free (reasoning on, max_tokens 600) + 2 nemotron fallbacks.
- Result: stopped after 2 decisions (1 step). Then 3 decisions in a row got empty replies from all three models → stop rule (3 model errors).
- Cause: reasoning models spent the whole token budget thinking (even 2000 tokens: finish=length, no answer; `effort: low` ignored). 9 free requests wasted on empty replies.
- Fix: `choose` runs with reasoning disabled (D-016) → answers in ~2 tokens.

## M05 attempt 2 — `runs/20261114-131526` (2026-11-14)
- Setup: as attempt 1 + reasoning off; capped at 22 calls by the remaining daily free quota.
- Result: 22 decisions, 241 confirmed steps, 4 map changes, $0, 82 s wall; video 2:48. Went bedroom → downstairs → bedroom → downstairs → bedroom; never found the front door. 3 wasted "press a" facing nothing.
- Cause (harness, not model): `explore <dir>` only tried edges pointing that way, so at the bottom wall it bumped once and stopped instead of sliding along the wall to the door.
- Fix: exploring prefers the furthest cells that way but tries sideways edges there too (D-017). Offline check: one `explore down` from the stairs exits the house; one `explore right` outside enters another building.
- Next: attempt 3 after the free quota resets.

## M05 attempt 3 — `runs/20261114-132601` (2026-11-14, after the daily quota reset)
- Setup: as attempt 2 + explore slides along walls (D-017); 45 calls.
- Result: 45 decisions, 215 steps, 44 map changes, $0, 163 s wall. Never left the house: after 7 decisions it chose "take known exit at x 6, y 1 going right" 38 times in a row, bouncing bedroom ↔ downstairs (both rooms have that exit at the same coordinates).
- Cause: (a) with reasoning off the model showed a strong position bias (answered "4" almost always); (b) asked afterwards to explain (2 calls), it said "map 37 … is a different building" — it only had text and opaque map ids, so a new map id looked like a new building; (c) the harness had no progress monitor yet.
- Fix (D-018): progress monitor withholds options repeated from the same spot; option notes; screenshot attached to every decision; model writes one short reason then `ANSWER: n`. With the screenshot (1 test call) it said "The player is inside a house…".
- Next: attempt 4 after the free quota resets.

## M05 attempt 4 — `runs/20261114-184617` (2026-11-14, after the daily quota reset)
- Setup: as attempt 3 + D-018 (progress monitor, option notes, screenshot, reason + `ANSWER: n`).
- Result: crashed after 32 decisions ($0, ~130 s): the disk filled up (131 MiB free) while saving video frame 2023, and no `summary.json` was written. Before the crash it had still not left the house. The replies are now sensible sentences ("I need to leave the house by walking through the open doorway…"), but it kept choosing the stairs, alternating between the two stair exits and "explore up", so the per-spot monitor let each one through twice.
- Fix (D-019): recording stops on a write error and the run continues; `--record` refuses to start with < 1 GiB free; a crash still writes `summary.json` (status `crashed`). Exits are counted per map (not per cell) by the monitor; exit notes say "where this run started" and how many times that map was entered.
- Next: attempt 5 once disk space is freed (about 16 free calls left today; or wait for the reset).

## Decision-quality work (D-022/D-023), 2026-11-14 — M05 task re-run
- Memory in prompts, planner role, GO x y with a coordinate-grid screenshot, exit marks, map notes. Comparison of `choose` models in docs/MODELS.md.
- Best: ling-3.2-flash entered another building at decision 15 (unrecorded) and 21 (recorded, `runs/20261114-220753/video/video.mp4`), vs 43 in attempt 5. super-vl and nano-omni never left the bedroom with the new prompt.
- Fixes from these runs: a refused GO answer now says why in the retry; stuck replanning at most every 3 decisions (was every decision); GO onto a known exit is refused with "known exit to map N"; config `choose` = ling.
- Open: perception (rooms read as "outside", invented doors); directed goals have no "done" signal (agent idles after success).

## Full-game runs (M06c), 2026-11-14 — main goal only, 100 decisions each
| Run | Code | Steps | Frames | Calls | Maps reached | Notes |
|---|---|---|---|---|---|---|
| `runs/20261114-230230` | old explore | 1,372 | 49,527 | 182 | 38, 37, 0, 40, 39 | 77 invalid replies (GO onto known exit refused → removed, D-027); bounced town ↔ neighbour house |
| `runs/20261114-232902` | screen-map explore (D-026) | 109 | 7,675 | 106 | 38, 37, 0, 39 | 12× fewer steps; talked to the same NPC 5×, never north of y 5 → D-029 |
| `runs/20261114-233917` | + reach notes, repeated talks (D-029) | 493 | 18,870 | 112 | 38, 37, 0, 40, 39 | reached y 2 (north edge); vision planner hallucinated "Route 1 / Viridian" |
| `runs/20261114-235206` | + text-only ultra planner (D-030) | 138 | 9,983 | 79 | 38, 37, 0, 40 | **starter obtained at decision 95** by own play (Oak trigger at y 1 → lab → fire Pokémon → no nickname); claim at #92 pending → late verification added |
| `runs/20261115-000213` | resume of run 4 (`--resume …235206-end`) | 3 | 5,084 | 29 | 40 | **GATE-STARTER confirmed** at start (claim #92, party 0→1; checkpoint `…000213-m02`); **won the rival battle** (FIGHT/SCRATCH ×6, CHARMANDER → L6); then stuck on the level-up stats page → D-031 |
| `runs/20261115-000650` | resume after the battle (D-031) | 136 | 6,294 | 70 (quota end) | 40, 0, 37 | post-battle pages all read; left the lab, read the lab sign, went home; explore stopped too often on moving NPCs → D-032 |
| `runs/20261115-101414` | new game, A13 perception + talk + D-035/36 (48-call cap) | 190 | 5,864 | 48 (15 plan) | 38, 37, 0, 39 | talk skill worked every time (Mom, Daisy, Town Map); took the rival's house door (13,5) for "Oak's Lab" and re-entered it 3×; explore ping-ponged left/right in town; missed the open path north at (10,1) (treated row y 1 as a wall) → D-037 |
| `runs/20261115-111128` | new game, D-037 + D-038 (48-call cap) | 174 | 5,375 | 48 (11 plan) | 38, 37, 0, 39 | read the TV and talked to Mom, Daisy, Town Map; edge hint shown 3× but the picker chose "explore left to find Oak's lab"; ~9 decisions exploring the fully-seen rival's house; "read the sign at (11,5)" warped back inside: the arrival on the door was reported before the game's own step out → D-039, D-040 |
| `runs/20261115-192856` | new game, rotation A (baseline: ling-3.2-flash + screenshot), D-042–D-044 (48-call cap) | 81 | 6,103 | 48 (18 plan) | 38, 37, 0, 40 | **got CHARMANDER at #71 (party 0→1)** with no rival's-house loop: talked to Mom, read 4 signs ("BLUE's house", "RED's house", Pallet Town), walked north into Oak's cutscene at #24, followed him to the lab; CHECK used correctly (5 "no" with the fact named); 11 of 18 plans were "new conversation" (one per sign read); 5 NEXT lines were GO onto a person/sign and dropped; no LEARNED notes written; planner read "BLUE received a CHARMANDER!" as the rival; ended at the rival battle start → D-045 |
| `runs/20261115-194858` | rotation B: ling-flash without screenshot, D-045 | 83 | 6,008 | 48 (16 plan) | 38, 37, 0, 40 | SQUIRTLE at #80 (milestone confirmed); no map 39; first LEARNED notes (one swaps bedroom and downstairs) |
| `runs/20261115-195440` | rotation C: super-vl picker, D-045 | 83 | 6,053 | 48 (17 plan) | 38, 37, 0, 40 | BULBASAUR at #76 (no milestone claimed); no map 39; wrong note "middle ball contains Bulbasaur" 3× |
| `runs/20261115-200038` | rotation D: particle-1 picker, D-045 | 54 | 5,568 | 48 (13 plan) | 38, 37, 0, 39, 40 | no starter; 12 of 35 picker calls fell back to super-vl (429); 4 invalid GO targets; entered the lab at #26 before Oak and left; 2 decisions in map 39; slow (708 s) |
| `runs/20261115-201315` | rotation A2: baseline repeated under D-045 | 82 | 5,794 | 48 (17 plan) | 38, 37, 0, 40 | SQUIRTLE at #76 (confirmed); no map 39; wrong note "Poké Balls … do not select the starter" |
| `runs/20261115-202704` | new game, D-046, 200-call cap (stopped by hand at ~133 calls) | ~175 | — | ~133 | 38, 37, 0, 39, 40 | went south to the lab before Oak's cutscene; Oak absent ("Gramps isn't around!"), so it went in and out of the lab and RED's house ~10× believing the starter event happens there; the north path out of town at x 10–11 was never on screen and no option pointed to unseen ground off screen (explore only looks at the current screen's edges); no RULED OUT line in any reply; quote-checked note "Oak's Lab is next door" (Mom's words, misread) → D-047 |
| `runs/20261115-204852` | new game, D-047 (before M07 code), 200 calls | 365 | 29,099 | 200 (33 plan) | 38, 37, 0, 40, 12, 1, 41, 33 | **best run so far**: Squirtle (#70, confirmed), won the rival battle (#~160, L6), Route 1 (POTION from the Mart clerk's helper), **reached VIRIDIAN CITY** and its Pokémon Center, Route 22; never found the Viridian Mart (no parcel). Picker calls: overworld 112, battle menus 24, fading screens 20 → D-050. 6 invalid replies (unfinished "GO x" and talk targets behind walls) |
| `runs/20261115-211551` | resume of 204852 in Viridian, M07 code + D-050 (100 calls; M07–M09 budget 100/300) | 251 | 22,955 | 99 (9 plan) | 33 | stayed on Route 22 all run: 6 wild battles won with the one-step fight option, SQUIRTLE L6 → L8 (BUBBLE), ended at 2/27 HP; 0 calls on fading screens (was 20 per 200); planner believed Route 22 leads to the Viridian Gym and never aimed for the Mart; wild wins "confirmed" trivial claims ("Nidoran nearly defeated") → D-051 |
| `runs/20261115-214005` | resume of 211551 (D-051, before goals) — stopped by hand at 32 calls (M07–M09 budget 132/300) | — | — | 32 | 33 | still on Route 22 trying to get back to Viridian to heal (SQUIRTLE 2/27); stopped to rerun with the goal system (D-052) |
| `runs/20261115-214519` | resume of 211551 with D-052 goals (stopped by hand at 75 calls; M07–M09 budget 208/300 incl. a 1-call planner probe) | — | — | 75 | 33, 1, 12, 41 | left Route 22, through Viridian to Route 1 and back into Viridian buildings; **the planner wrote no goal line in any reply** (optional lines are ignored), and the code-written Explore goal went against the owner's intent → D-054 |
| `runs/20261115-215704` | resume of 211551 with agent-written goals (D-054), 85 calls (M07–M09 budget ~299/300, done) | 83 | 1,138 | 85 (3 plan) | 33, 1 | **goals worked** (its own list: 1 active heal Squirtle, 2 explore the Route 22 corridor, 3 read the sign, 4 progress toward the Viridian Gym; kept across plans), but ~75 calls were spent in START → ITEM: the bag list partly covers the START menu's border, the screen was "unknown" and only raw buttons were offered, so the Potion was never used; 10 pending milestone claims ("Potion selected…") → D-055 |
| `runs/20261115-221530` | new game, goals D-054 (stopped by hand after 4 plans) | — | — | ~15 | 38, 37, 0 | the agent's own goals from the start (explore the room, leave the house, starter, deliver Oak's Parcel: model knowledge), updated after each event; positional line numbers were matched as ids and scrambled the list → D-056 |
| `runs/20261115-221815` | new game, D-056 goals (stopped by hand at 64 calls for the owner's review) | 74 | — | 64 (12 plan) | 38, 37, 0, 39, 40 | went in and out of its own house (5,5) and RED's house ~5× each believing (5,5) was the lab; goal "get a starter" active ~60 decisions with no record of what was tried → D-057 |
| `runs/20261115-223426` | new game, D-057/D-058 (journey trail, map names, tried lists, stuck review), 92 calls (last of the day) | 166 | 12,602 | 92 (18 plan) | 38, 37, 0, 40 | **no house loop**: straight out, north to Oak's cutscene, CHARMANDER at #64 (earliest so far), rival battle won (#135, evidence "trainer battle won"), out of the lab at #143; goals kept and updated with tried approaches (done marked, stuck review fired once during the lab cutscene); ended searching Pallet's north edge for the way to Route 1. Bugs fixed after: "tried: none" stored, the rival's "received" text confirmed a repeated claim, the same page logged 3× as evidence → D-059 |
