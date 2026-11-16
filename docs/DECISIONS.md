# Decisions and deviations log

Append one entry per engineering decision that deviates from or fills a gap in the design. Newest at the bottom. Keep entries to 3–5 lines.

Format:
```
## D-001 YYYY-MM-DD <short title>
What: ...
Why: ...
Impact / rollback: ...
```

## D-001 2026-11-14 Add Pillow as a runtime dependency
What: `uv add pillow` (13.0.0) alongside PyBoy 2.9.0.
Why: PyBoy's `screen.image` and screenshot plugins require Pillow; screenshots are needed for smoke checks and later run artifacts.
Impact / rollback: small, standard dependency; remove if screenshots move to raw `screen.ndarray` only.

## D-002 2026-11-14 Smoke boot ticks 1500 frames, not ~300
What: `scripts/smoke_boot.py` ticks 1500 frames with no input.
Why: at 300 frames the screen is still the copyright page; the title screen appears by ~1500 (verified with a 300-frame contact sheet).
Impact / rollback: smoke script only; not an agent action, so no budget implications.

## D-003 2026-11-14 Runner wraps an injected emulator; pytest skips ROM tests by default
What: `Runner(emulator)` + `Runner.open(rom)` factory; ROM-free tests use a fake emulator. `pyproject.toml` sets `addopts = "-m 'not rom'"`; `-m rom` runs ROM tests.
Why: lets bounds/release/stop logic be tested without a ROM; matches CLAUDE.md commands.
Impact / rollback: none on gameplay; tests may reach `runner._emu` only inside helpers labelled INSTRUMENTED-FIXTURE.

## D-004 2026-11-14 Runner limits and input semantics
What: `press(button, hold_frames>=1, release_frames>=1)` always releases (try/finally); hold ≤600, wait/release ≤3600 frames; headless runs at unlimited speed; `close()` releases all and calls `stop(save=False)`. `frames` in results is the emulator frame-count delta, not the requested count.
Why: PyBoy applies press/release on the next tick, so ≥1 release frame is needed for "nothing stays held" (R01). Verified: hJoyInput 0xFFF8 shows the bit one tick after press and clears one tick after release.
Impact / rollback: limits are constants in `runner.py`.

## D-005 2026-11-14 Stale-action rule and save/load semantics
What: `press`/`wait` take optional `epoch=`; a mismatch returns `rejected=True`, 0 frames, no inputs, step unchanged. Only epoch is checked, not step (one observation may justify several presses). `save_state` writes atomically and refuses to overwrite; `load_state` bumps epoch even when loading fails.
Why: A3 says old-epoch actions are rejected with no input; a half-restored emulator must not accept old decisions. Overwrite refusal protects the last good state (full checkpoint generations come in M06).
Impact / rollback: the controller (M03) must always pass `epoch`; making it mandatory then is a one-line change.

## D-006 2026-11-14 setup_newgame gates on screen text, then on a still screen
What: each fixture step waits (bounded) for its text in the tile buffer, then for the rendered frame to be unchanged over 4 frames, before pressing. Dialogue presses A only while ▼ is visible. Done = no text-box corner tile, non-blank screen, unchanged for 30 frames.
Why: measured that a press sent the moment menu text appears in wTileMap is ignored; it works 4 frames later. The tile buffer runs ahead of the screen and the menu's input loop. Waiting for a still screen addresses that cause instead of adding presses or fixed delays. M03 controllers will meet the same gap.
Impact / rollback: fixture only. State is saved ≤30 frames after the first controllable frame (exact first frame is not observable without privileged reads).

## D-007 2026-11-14 Watch/manual modes live in Runner; manual play bumps epoch
What: `Runner.open(rom, watch=True)` = SDL2 window, real-time, sound on. `run_manual(save_to)` ticks until the window closes, bumps epoch, optionally saves to a new file (checked before play). CLI: `pokemon-agent setup-newgame [--watch] [--out]`, `pokemon-agent play --state S [--save-to N]`. `__init__.main` stub removed; entry point is `pokemon_agent.cli:main`.
Why: A4 (manual play is a separate command, no hot takeover); keeps PyBoy inside runner.py.
Impact / rollback: `--watch` for agent runs gets wired when the agent loop exists (M04a).

## D-008 2026-11-14 rom_profile: SHA-gated readers; `transitional` deferred to step outcomes
What: `rom_profile.py` holds only A2 addresses; `read_nav` returns `current` or `unavailable` (unknown SHA-1). Unexpected facing/battle bytes decode to "unknown". Runner records `rom_sha1` at open. Fixture-only addresses (options, names, joypad) stay in fixture/test code, listed separately in ROM_PROFILE.md.
Why: A8. A `transitional` status needs frame evidence (fade/blank), which belongs with `step`'s `scene_transition` outcome (M03a); RAM alone can't say it (wCurMap flips mid-fade and is already set at the title menu).
Impact / rollback: M03a must add the transitional/scene_transition logic.

## D-009 2026-11-14 Tile-buffer decoder: bordered boxes + mode precedence
What: `screen.decode` finds complete bordered boxes (0x79–0x7E); dialogue = full-width box on rows 12–17; menu = box with ▶ or ▷; naming = box with ≥3 rows of ≥8 single-letter tokens; free text = runs of ≥2 letters outside boxes. `classify_mode` precedence: battle (A2 flag) > transition (uniform frame) > naming > unknown (broken box) > choice (menu + dialogue) > menu > dialogue (only box) > overworld (no boxes, no free text) > unknown. Options split by line; mid-line ▶ raises `inline_cursor` instead of guessing.
Why: A1 says tile buffer first, vision fallback for the rest; precedence keeps any doubtful screen `unknown`.
Impact / rollback: YES/NO and battle menus only tested synthetically; real checks in M03c / M07.

## D-010 2026-11-14 step(): one calibrated 2-frame tap, outcome from observation only
What: `controller.step(runner, direction, epoch=)` (epoch mandatory) rejects without input unless the fresh observation is `overworld` with nav `current`. Sends one 2-frame tap, then observes every frame: battle → `interrupted:battle_started`; map change or blank frame → waits (≤180 f) for new scene drawn + still → `interrupted:scene_transition` (+`map_changed`), else `uncertain:transition_in_progress`; other mode → `interrupted:<mode>_appeared`; x/y change → `completed:position_changed`; facing change held 8 f → `completed:turn_only`; nothing by 40 f → `no_progress` with `input_ignored` if the player was facing elsewhere (a wall still allows turning) or `possible_blockage` if facing the same way.
Why: calibration over 4 frame phases — the game reads the joypad every other frame; a 1-frame tap is sometimes missed, 3+ frames from another facing sometimes walks; 2 frames always turns-only from another facing and always moves exactly one tile from the same facing. After a warp the game ignores input ~24 frames with no visible cue, so `step` reports `input_ignored` instead of waiting a guessed delay or claiming a wall.
Impact / rollback: navigation (M04b) treats `input_ignored` as retryable, `possible_blockage` as non-permanent. `environment.observe` sets nav `transitional` on blank frames (closes D-008).

## D-011 2026-11-14 advance_one_page readiness = ▼ drawn on the rendered screen, else a full blink cycle of stable text
What: wait (≤600 f, no input) until the dialogue's ▼ tile is in the tile buffer AND its 8×8 cell is drawn in the rendered frame; or, with no ▼, text unchanged for 80 f (> one ▼ blink cycle) → flagged `no_prompt`. Then exactly one 2-frame A; inspect ≤60 f: lines changed → `completed:page_advanced`; overworld → `completed:dialogue_closed`; choice/menu/naming/battle/transition → `interrupted`; nothing → `no_progress:a_ignored`. One page recorded per call; pages are never deduplicated or filled in.
Why: measured — an A on the frame ▼ first enters wTileMap is missed; one frame later works. The screen redraws the tile buffer in thirds (every 3 frames), so "screen still" is not a valid readiness test (it is true before ▼ is drawn); "▼ visible to a player" is. Gen 1 final pages wait for A with no ▼ (Mom's last page, Oak's "Don't go out!"), so the no-▼ path is needed; it costs 80 frames per such page.
Impact / rollback: `screen.Box.prompt_at` and `screen.cell_drawn` added. The same rendered-cell test could replace the fixture's still-screen gate (D-006) later.

## D-012 2026-11-14 Menus: select_visible_option with verified moves; settle gate; page-style boxes
What: `select_visible_option(label, epoch=)` requires mode choice/menu, exactly one visible option equal to `label` (else rejected), no inline cursor. Before each press waits until ▶ is drawn and the menu unchanged for 4 frames; moves one up/down at a time and checks ▶ moved (≤20 f) else `no_progress:cursor_not_moving`; presses A only with ▶ on the target; confirmed when the menu box changes/disappears (≤60 f) else `no_progress:a_ignored`. `advance_one_page` boundary results now carry `choice` (labels + selected or None). Decoder: second border family (0x63–0x6F, Pokédex-style full-screen page) recognised; any full-width box reaching the bottom row counts as a dialogue page; empty non-dialogue boxes (being drawn) don't change the mode.
Why: measured — menus accept input 1 frame (starter YES/NO) or 2 frames (nickname YES/NO) after ▶ appears, once while ▶ was already drawn, so "▶ drawn" (D-011's rule) is not sufficient for menus and there is no visible cue. 4 stable frames = 2× worst measured; misses are still reported, never retried. Inspecting a starter shows a dex page that was `unknown` before.
Impact / rollback: constants in controller.py. Horizontal menus (battle FIGHT/PKMN grid) unsupported until M07.

## D-013 2026-11-14 Model adapter on stdlib urllib + certifi; per-role max_tokens; agent skeleton
What: `models.py` = one OpenAI-compatible adapter over `urllib` (no HTTP library); CA bundle from `certifi` (new small dependency); network errors → `ModelError`. Spend guard refuses non-`:free` models before any request while `max_spend_usd = 0`, plus `max_calls_per_run`, request pacing (`requests_per_minute`), 429 backoff (Retry-After or 2^n s, ≤3 retries, one logical call). Reported cost accumulated; `cost_source` reported/unknown. Roles may set `max_tokens` in config. Models: choose/interpret `nvidia/nemotron-3.5-super-vl:free`, plan `nvidia/nemotron-3-ultra-550b-a55b:free`. `agent.py` skeleton: one `choose` call per action over a legal option list, one malformed-reply retry then a safe `wait`, stop on spend/call budget or 3 consecutive model errors. `runlog.py` + `tools/summarize_run.py`. CLI `pokemon-agent run`.
Why: python.org Python 3.12 on this Mac has no trust store (CERTIFICATE_VERIFY_FAILED); certifi avoids changing the system Python. Smoke test: gemma-4 `:free` models 429 (upstream), nemotron answered at $0 but spends 70–300 hidden reasoning tokens, so 10-token budgets returned empty text.
Impact / rollback: the skeleton calls the model per action (incl. per tile) — acceptable only until M04b's navigation skill; free-tier 429s and 1–8 s latency make per-tile calls slow.

## D-014 2026-11-14 Spatial memory + navigation skills; agent offers skills, not tiles
What: `memory.SpatialMemory` (A5) fed only by `step` results: visited cells; confirmed edges (1-tile moves assumed reversible, longer moves one-way); blocked counts per (cell, dir) — BFS avoids an edge only after 2 failures and a later success clears it; warps one-way until the reverse is walked; leads = untried (cell, dir) at reachable cells; ASCII map; JSON round-trip. `navigation.navigate_to` (BFS over known moves, checked step loop, turn_only repeats, one input_ignored retry, ≤3 replans), `explore(direction)` (push the frontier lead furthest that way until no lead, a failure or an interruption), `take_warp`. Agent overworld options: explore <dir> (only where a lead exists), take known exit, single steps, A, Start; prompt carries the ASCII map.
Why: A5; X08-07 baseline; keeps model calls per decision, not per tile (scripted test: 3 calls → many steps).
Impact / rollback: memory is per run (persisted with checkpoints in M06). `explore` may walk many steps on one decision — bounded by max_steps=200 and every step is still checked.

## D-015 2026-11-14 Run recording, transcripts, free-quota cap, fallback models
What: `--record` — Runner frame sink (every 2nd frame, game time) → `recording.Recorder`: game ×3 + decision panel (goal, what the model saw, options, reply, latency, result), identical frames merged into one PNG with a longer duration, ffmpeg concat list; encodes `video.mp4` if ffmpeg exists, else writes `make_video.sh`. Model thinking does not tick the game, so each decision is shown as a held frame. Always: `transcript.md` (exact prompt, raw reply, choice, result per decision). `--verbose` prints decisions live. `Models.free_quota()` reads OpenRouter `/key` → `free_model_daily_requests`; `run` caps calls at min(--max-calls, remaining − 2) and refuses to start at 0. Roles may list `fallback` models (each passes the spend guard; 1 retry per model when fallbacks exist; empty replies count as failures). `--goal` allowed only with `--label TARGETED-AUTONOMY-TEST`.
Why: owner wants to watch/record agent runs (planned YouTube write-up) and stay inside the 50/day free quota. Pillow-only recording avoids a new heavy dependency; ffmpeg is optional. Multi-account key rotation was declined: OpenRouter Terms §7(3) forbid multiple accounts to bypass use limits.
Impact / rollback: recording ticks frame by frame (slower, still faster than real time).

## D-016 2026-11-14 `choose` role runs with reasoning disabled (per-role `extra` body passthrough)
What: roles may set `extra` (merged into the request body). `choose` = nemotron-3.5-super-vl:free with `reasoning = {enabled = false}`, max_tokens 50. `explore` that only hits walls now reports `blocked:no_more_leads_that_way` instead of `failed:no_lead`.
Why: first M05 run (runs/20261114-131106) stopped after 2 decisions: on the real ~210-token prompt all three free nemotron models reasoned until max_tokens (also at 2000: finish=length, ~7k chars of reasoning, no content); `effort: low` was ignored. With reasoning disabled the answer arrives in ~2 tokens. That run spent 9 free requests on empty replies (3 decisions × 3 fallbacks).
Impact / rollback: `plan` keeps reasoning (large budget). If choice quality is poor, try reasoning on with a much larger budget for `choose` only at decision points that matter.

## D-017 2026-11-14 explore(direction) slides along walls
What: `SpatialMemory.frontier(direction)` now considers untried edges of any direction except the opposite one, ranked by how far the cell lies in `direction`, then edges pointing `direction`, then nearest.
Why: M05 attempt 2 (docs/RUN_LOG.md): the agent bumped the bottom wall downstairs once and stopped; the door was 4 tiles along that wall. Sliding along walls is how a player finds a door, and needs no map knowledge.
Impact / rollback: offline ROM regression `test_explore_slides_along_walls_to_exit_and_find_another_building`.

## D-018 2026-11-14 Progress monitor, informative options, screenshot + one-sentence reason per decision
What: (1) progress monitor (spec §7): in the overworld, an option already chosen twice from the same (map, x, y) is withheld; the prompt lists what was withheld and why; if everything is withheld, all come back. (2) option notes: explore shows untried edges that way; exits show how many cells of the destination map are already walked. (3) `choose` gets the current screenshot (`vision = true`, A2 allows the frame) and answers "one short sentence, then ANSWER: n" (max_tokens 150, reasoning still off); `parse_choice` accepts only `ANSWER: n` or a bare number (numbers in prose are ignored); fallbacks are vision-capable models. The video panel shows the model's sentence.
Why: M05 attempt 3 (docs/RUN_LOG.md): with reasoning off and text only, the model answered "4" 38 times, bouncing between bedroom and downstairs; its stated reason (tested afterwards) was "map 37 is a different building" — opaque map ids look like new buildings when it cannot see the screen. Tested with the screenshot it recognises it is inside a house.
Impact / rollback: ~750 prompt tokens per decision with the image (free). Offline regression: an always-"4" model no longer ping-pongs through one exit.

## D-019 2026-11-14 Run robustness on full disk; progress monitor counts exits per map
What: (1) `Recorder` catches `OSError` on frame/list writes, stops recording, reports it at the end; the run continues. `run --record` refuses to start with < 1 GiB free. An exception inside an episode closes the run log with status `crashed` before re-raising. (2) The progress monitor keys known exits by (map, exit) instead of (map, x, y, exit); other options stay per spot. Exit notes add "where this run started" (start map id from the first observation) and "entered N times" (`MapMemory.arrivals`, counted on warps, serialized with a default of 0).
Why: M05 attempt 4 crashed on ENOSPC with no summary; before that the model bounced up and down the stairs through two different exit cells and "explore up", each allowed twice per spot.
Impact / rollback: no extra reads (start map and arrivals come from observed nav). Revert `_pick_key` to per-spot to undo (2).

## D-020 2026-11-14 Checkpoint bundle, end-of-run checkpoints, `run --resume`
What: `checkpoint.py` writes `checkpoints/<name>/` with `emulator.state`, `agent.json` (`AgentState`: goal, spatial memory, history, progress-monitor picks, start map, decision count), `runtime.json` (ROM SHA-1, PyBoy/Python versions, epoch, step, frame) and `metrics.json` (`run` and `cumulative` counters). Built under a temp name, renamed into place, `manifest.json` written last; no manifest = incomplete = refused; never overwrites. No file hashes (A3 defers SHA manifests; ROM SHA-1 is checked). Every non-crashed `run` ends with `checkpoints/<run_id>-end` (episode returns between decisions = safe boundary). `run --resume <ckpt>` restores emulator + agent state together (epoch bumps), labels AUTONOMOUS-CHECKPOINT, keeps the checkpoint's goal, starts a new run folder whose counters start at 0 with `counters_before` in the manifest, so nothing is double-counted.
Why: spec §10 / X08-09 / R12; and the free quota (50/day) makes multi-day runs the normal case.
Impact / rollback: checkpoints are ~70 KB each (git-ignored). Milestone-triggered checkpoints come in M06b.

## D-021 2026-11-14 Milestone candidates: model claims, code verifies, checkpoint at the boundary
What: the system prompt lets the model add `MILESTONE: <few words>` when the screen shows "a lasting achievement toward the goal (something obtained, won or completed)" — generic, no story steps named. The coordinator records a candidate (decision, wording, observation ref, mode, map/x/y, on-screen text, last 3 actions) before sending any input for that decision (safe boundary), writes `milestones.jsonl` + a `milestone` event, and calls the checkpoint hook (`checkpoints/<run_id>-mNN`). Status is `confirmed` only if an allowed read substantiates it: the party count (`wPartyCount` 0xD163, pulled forward from M07's A2 party summary) grew since the last confirmed milestone; otherwise `pending_review`. A repeated wording is a duplicate unless it can now be confirmed (so an early claim does not block the real one). A failed checkpoint write is recorded as `checkpoint: null` + error, never claimed. Each decision also logs `party_count_changed` for evaluation (whether the agent noticed); it is not shown to the model.
Why: spec M08-15 / §7 milestones / GATE-STARTER ("Agent recognizes it and triggers metrics + coherent checkpoint").
Impact / rollback: one extra prompt sentence. Badge/Champion verifiers come with M09+. Party count is the only new read and is inside A2.

## D-022 2026-11-14 Memory in the prompt, planner role, GO x y, grid screenshot
What: (1) **Code-written memory** goes into every prompt: "Maps you know" (per map: cells walked, entries, exits found with targets), an event journal (map changes with first-visit/entry count, first text page read, plans, milestone claims; last 8 shown, 50 kept), the arrival note ("You came onto map 0 from map 37 at decision 4 … going back returns to map 37"), and the last 6 actions numbered by decision. (2) **Planner** (`plan` role, planner.py): called on run start, map change, every 8 decisions, or 3 decisions without moving; gets the same facts plus its previous plan and the picker's last 5 one-sentence observations; replies SITUATION / PLAN / NEXT, shown to `choose` every turn. A failed plan call keeps the old plan (counted `plan_errors`). No `plan` role in config = no planner. (3) **GO x y**: the screenshot sent to the model is enlarged ×3 with a red grid labelled in map coordinates (the player always stands in the block at screen pixel 64,64, so labels come from x/y only; no tile or collision data). `ANSWER: GO x y` is accepted for visible cells, other than the current one, and runs `navigation.go_to`: known path if any, else the untried edge nearest the goal, giving up after 12 iterations without getting closer. (4) Plain `step` retries once on `input_ignored` (right after a warp). (5) Explore options no longer show meaningless edge counts.
Why: owner review of the 2026-11-14 probe: models identified the target ("door at the bottom") but could only pick explore or single steps, and nothing told them they had already left the house. Choose-only memory would ask the cheapest per-turn call to also maintain the story; facts belong to code (spec §8), interpretation to a rarer, stronger call (spec §7).
Impact / rollback: +1 plan call per map change (~10–20% more calls); prompt ~2× longer. Remove `[roles.plan]` to disable the planner.

## D-023 2026-11-14 Model config after the probe
What: `plan` = nemotron-3-ultra (best probe decisions; text only), reasoning off, 400 tokens. `choose` fallbacks gemma-4 (429 on every call) replaced by ling-3.2-flash and nemotron-3-nano-omni (vision, answered). `choose` primary unchanged until episode comparisons (docs/MODELS.md).

## D-024 2026-11-14 Screen map in prompts and navigation (A11)
What: `screen_map.py` builds, per overworld observation, the 10×9 visible cells as `.` walkable, `#` blocked, `D` door/exit, `P` person (A11 reads), cross-checked against PyBoy's collision grid on the ROM. The prompt shows it as a compact grid (replacing the walked-cells ASCII map) plus "Doors/exits on screen" with what memory knows about each (leads to map N / you came out of it / not used yet). The screenshot labels doors `D` or `>N`. `go_to` routes over visible walkable cells first (people block), falls back to memory and untried edges; arriving on an exit mat that didn't trigger, it keeps walking the same way once. Prompts tell both roles to trust the Screen grid over their impression of the image. Plain text rows chosen over JSON: same facts, about half the tokens.
Why: free vision models misread rooms (invented doors, "outside" while inside); owner approved on-screen walkability, door positions and sprite positions (A11).

## D-025 2026-11-14 Conversations are remembered whole and trigger the planner
What: dialogue pages advance without a model call (one legal option), so the agent never "heard" them. Now every page read is collected; when the dialogue box is gone the whole conversation becomes `last_talk` (shown in full, in order, for 12 decisions, max 900 chars), a one-line journal entry, and a planner call ("a conversation just ended"). A conversation still in progress is shown as "Conversation so far".
Why: owner review of the 2026-11-14 recorded run: Oak's "Wait! Don't go out!" scene and his leading the player to the lab were invisible to the agent, which kept trying to walk during the cutscene.

## D-026 2026-11-14 Explore rebuilt on the screen map; GO pushes off exit mats
What: `explore <dir>` now walks toward the reachable visible walkable cell furthest that way, re-looking after every step; never steps on a door (routes avoid `D`); never bumps a cell the screen shows blocked; stops when a door or person not seen at its start comes into view (`new_door_or_person_in_view`), when no ground lies further that way, on interruption, or after 24 steps (was 200). Exits are taken with GO (doors are visible now). The old memory-lead explore remains as a fallback when there is no screen map. GO arriving on an exit mat that did not trigger now steps toward the blocked side (down first), which is how mats at a map edge work.
Why: owner: explore cost many steps and game time (one call walked 170 steps); steps and game time will be optimisation metrics. ROM regression: downstairs → outside → another building in ≤ 60 explore steps.

## D-027 2026-11-14 GO onto known exits allowed again; planner may use its game knowledge
What: (1) The D-022-era refusal of `GO` onto a known exit cell is removed: in a dead-end room the door you came in by is the right way out; door labels ("leads to map N, you came out of it") and the progress monitor already cover ping-pong. (2) The planner prompt says to use what it knows about how Pokémon Blue is played while trusting the given facts about where it is (the model's own knowledge, not a coded route).
Why: first full-game run `runs/20261114-230230`: 77 invalid replies / 28 forced waits came from that refusal; the agent never headed north to start the story.

## D-028 2026-11-14 Battles: text is dialogue, grid menus, cursor lists without corners
What: (1) `classify_mode` in a battle classifies boxes like anywhere else (battle text → `dialogue`, advanced without a model call; FIGHT/moves → `menu`), ignoring overlapping-box "broken" reports (normal in battle); only box-less screens (animations, HP bars) are `battle`, whose single legal option is `wait` (no model call). (2) Decoder: 2-column menus (FIGHT PKMN / ITEM RUN) detected from a cursor-slot column shared by all rows; `Box.cells` gives (option, row, column) and `select_visible_option` moves up/down then left/right, verifying ▶ after each press. (3) A ▶ outside any decoded box yields a cursor list (the battle move list, whose top-left corner is drawn over); "-" empty move slots are dropped. (4) Prompt says "In a <wild/trainer> battle. On screen: <names>". (5) Own-party reader (A2: name, level, HP, status, moves+PP; move names from the ROM's text table at 0xB0000) shown as "Your party".
Why: M07; the rival battle follows the starter immediately. ROM test drives the real rival battle: menu grid, FIGHT, move list, GROWL with inputs (down, a), battle text page.

## D-029 2026-11-14 Novelty and repetition facts: reach notes on explore, repeated conversations
What: each `explore <dir>` option notes how far the agent has walked that way on this map ("never walked up past y 5 on this map", from memory). Conversations are counted by exact text; a repeat is marked in the journal ("heard 2 times now: nothing new") and in the shown conversation ("You have now heard exactly this 2 times."). `AgentState.from_dict` now uses keyword arguments.
Why: full-game run `runs/20261114-232902` (new explore: 109 steps / 7,675 frames for 100 decisions vs 1,372 / 49,527 before) spent decisions 7–71 talking to the same NPC five times and never walked north of y 5.

## D-030 2026-11-14 Planner = text-only ultra; late verification of milestone claims
What: (1) `plan` role back to nemotron-3-ultra without the image: the vision planner (super-vl) invented place names and room types from screenshots; the text prompt now carries the Screen grid. Place names only when on-screen text said them. (2) A `pending_review` claim made ≤ 10 decisions before an observed party increase is confirmed at that moment (`verified_by` says how many decisions after the claim), with its milestone checkpoint; also checked once at episode start (resume).
Why: full-game run 4 (`runs/20261114-235206`) obtained the starter by its own play at decision 95 (Oak triggered at the north edge, chose the fire Pokémon, declined a nickname) but had claimed the milestone at the YES prompt (decision 92), 3 decisions before the party grew.

## D-031 2026-11-15 A text page beside info panels is dialogue
What: `classify_mode` returns `dialogue` when a dialogue box is shown and no box has a cursor, even if other boxes are present (was: only when it is the sole box). The level-up stats panel next to "CHARMANDER grew to level 6!" waits for A with no ▼; `advance_one_page` handles it via the no-▼ stable-screen rule (D-011).
Why: resumed live run `runs/20261115-000213` won the rival battle, then waited 37 times on that screen (classified as box-less battle → only `wait`). ROM test now plays the whole rival battle to the overworld.

## D-032 2026-11-15 GO to remembered off-screen cells; explore ignores wandering people
What: (1) `GO x y` accepts any cell on the current map within 20 steps (was: visible only); `go_to` already walks toward off-screen goals and gives up when it cannot get closer. Parsing tolerates "GO x y 12 y 14". (2) `explore` stops for a newly visible door or when more people are visible than before, not when a wandering person changes position.
Why: continuation run `runs/20261115-000650`: 4/7 invalid replies were GO to a door the planner remembered just off screen; explore stopped after 1–2 steps in town because NPCs moved.

## D-033 2026-11-15 Map notes rest on text heard on that map
What: the code keeps the first words of up to 3 distinct conversations per map (`heard_on`) and shows them in "Maps you know" as `heard here: "..."`. Planner map notes are shown as `planner's guess`, and a guess with a place word (route/city/town/center/mart/gym/lab/forest/cave/house) that no text heard on that map contains is marked unconfirmed. The planner prompt says earlier guesses are not facts and must be rewritten when contradicted.
Why: run `runs/20261115-080850` resumed with notes "0 = Prof. Oak's Lab", "37 = Route 1" (really town and house); the picker then said it was "on Route 1" while indoors. Wrong notes were fed back to the planner as "your note" and compounded across runs.

## D-034 2026-11-15 Talk skill; replan after resume
What: (1) New option kind `talk` (one per person/object on screen, plus `ANSWER: TALK x y` for any visible cell such as a sign): `navigation.talk_to` walks to the nearest reachable cell next to the target (across one blocked cell, e.g. a counter, only when nothing next to it is reachable), turns to face it, presses A, and succeeds when a text box or menu opens. A person who walks off is followed within 2 cells, up to 4 looks. (2) A resumed run asks the planner on its first decision (the checkpoint's plan may be wrong). (3) Planner prompt: map notes describe the room; names come from the Town Map line.
Why: owner watched the agent plan to talk to someone, then fail to stand next to them, face them and press A; and a resumed run kept a plan saying the house was "on Route 1".

## D-035 2026-11-15 Remembered screens, plan feedback, module split
What: (1) Memory keeps every visible cell ever seen per map (`seen`: walkable / blocked / exit; people count as walkable since they move), recorded at each step and decision. `go_to` routes over it to a remembered off-screen cell (the current screen overrides memory, people block), falling back to walking toward it. The planner gets a sketch of the remembered map around the player (± 12 cells, `?` = never seen). (2) The planner is told what its previous plan achieved (new cells walked, new maps, new conversations) and, when nothing new was reached, that the plan is not working. (3) `GO` to a cell known to be blocked or a person is refused with a pointer to `TALK x y`. (4) `agent.py` split by job: `options.py` (what the agent can do), `prompt.py` (what models read), `state.py` (what it remembers), `milestones.py`; `agent.py` keeps the loop, `choose` and `make_plan`.
Why: review of the decision loop. In run `20261114-233917` the planner rewrote the same plan 8+ times with no progress; GO to a wall made go_to wander 15 steps into a door; anything that scrolled off screen was forgotten except walked cells.

## D-036 2026-11-15 Signs on the screen grid
What: visible sign/readable-object cells are `S` on the screen grid, the planner sketch and remembered `seen` cells; each visible sign is offered as "read the sign at x, y" (the `talk` skill), `TALK x y` on one resolves to it, and `GO` onto one is refused with a pointer to TALK. Positions only (A13).
Why: the owner approved sign positions; before, a sign looked like any wall, so the agent could not know where reading was possible.

## D-037 2026-11-15 Door facts, edge cells, fewer replans, explore stops only for never-seen doors
What: (1) "Doors/exits on screen" adds what code knows about the map a used door leads to: its Town Map name and the first conversation heard there. (2) Reachable open cells numbered below 0 (past this map's top/left edge) are called out as a way to the next area. (3) The planner runs on a map's first visit only (not on every re-entry), and after a conversation only if it was new. (4) `explore` stops for a door never seen before on this map (from remembered screens), not for one that scrolled off and back.
Why: run `20261115-101414`: 15 of 48 calls were plans (re-entries, repeated talks); the planner decided the rival's house door was "Oak's Lab" although the sister there had said "RED is out at Grandpa's lab"; explore went right/left/left/right/left/left in town because the same door kept re-entering view; at (5,2) the open path north at x 10 (y ≤ 0, the next area) was read as "a wall at y 1".

## D-038 2026-11-15 Remember who is in each building and what each sign says
What: per map, code keeps the appearances of people/objects ever seen there (`people_seen`, up to 6) and the text of each sign read (`sign_texts`, keyed by cell; set when the talk skill opened a sign and its conversation ends). Shown in "Maps you know" (`seen here: …; signs: (11,5) "RED's house"`), on the door line for the map a door leads to (`seen there: young woman, red device on a table`), and as "Signs on screen: (11,5) says "RED's house"; (13,13) not read yet". `maps_summary` now takes the state.
Why: owner saw the agent take the rival's house for Oak's lab and re-enter it several times (run `20261115-101414`). A player tells buildings apart by who is inside and by the sign beside each door; Pallet Town's three signs read "BLUE's house", "RED's house", "OAK POKéMON RESEARCH LAB" through the talk skill.

## D-039 2026-11-15 Wait for the game's own step out of a door
What: after a scene transition, if the player stands on an exit cell, the controller watches up to 20 frames for a move it did not ask for (the game walks the player one step out of an outdoor door, measured 12 frames after the scene is still) and, if it comes, waits until the screen is still again (≤ 40 frames). Indoor arrivals on a mat cause no move, so nothing else changes. Bounded, and based on observed position, not on a flag.
Why: run `20261115-111128`: leaving the rival's house was reported at (13,5) (the door) while the game was about to move the player to (13,6); the next skill planned from the wrong cell, its "left" press arrived as the game's step down, and its "up" walked back into the house.

## D-040 2026-11-15 Explore only where there is something new to see; say when it leaves the map; ignore "MILESTONE: none"
What: `explore <d>` is offered only if reachable walkable ground lies on the screen's last row/column that way with a never-seen cell beyond it (`ScreenMap.open_edge`); an explore whose way passes this map's top/left edge says "(open past this map's edge: leads to the next area)" (`ScreenMap.off_map`, also used by the prompt's edge line). `MILESTONE: none / none yet / no / n/a` is not a claim.
Why: same run: ~9 decisions exploring a small house already fully seen; the picker chose "explore left" while "explore up" would have left town to the north; a "MILESTONE: none yet" was recorded as a candidate.

## D-041 2026-11-15 Planner: always ultra, no self-anchoring
What: (1) `plan` has no fallback model. A failed planner call keeps the previous plan, logs `plan_error`, keeps its trigger and retries no sooner than 3 decisions later (`planner.RETRY_AFTER`); budget/spend errors are no longer swallowed by the planner. (2) The planner prompt shows the previous plan once (as "Current plan"), says it is an earlier guess to check against code-written facts, and no longer includes the picker's sentences. (3) Planner MAP NOTES removed (code now writes names, people, signs, text per map); the reply has three parts. (4) A page's first line that repeats the previous page's last line (text scrolling) is kept once.
Why: in run `20261115-111128` ultra timed out (60 s) and super-vl silently wrote 10 of 11 plans; in both recent runs the planner's earlier "39 = Oak's lab" came back through the duplicated plan, four picker notes ("I'm back in Oak's lab") and its own map notes (also mis-parsed into map 0's line). Probe on the same moment: before, NEXT "GO 11 5" with "39 = Prof. Oak's lab"; after, NEXT "explore up" (north) using "the lab didn't contain Oak - only a young woman and a Town Map device"; prompt 2575 → 2010 tokens. Ultra still names the building "Oak's Lab".

## D-042 2026-11-15 Two views of the context (owner's quality brief, Task 1)
What: `prompt.describe` is now ordered section functions; `CHOOSE_SECTIONS` (picker: where, battle, party, arrival, plan, maps here and behind visible doors, last conversation, screen, history, withheld) and `PLAN_SECTIONS` (planner: all maps, the 8 most recently entered in full and the rest by name, 20 events instead of 8, no withheld list) plus the planner's own extras (why, sketch, nearby places, progress). Every model call logs `sections` (characters per section) and the planner's `trigger`. No more `#n new plan` events; history lines use `Option.short` and both history and events keep 50 entries. Removed the dead `max_tokens=20`; `pick_key` is public; planner docstring fixed.
Why: brief `claude/AGENT_QUALITY_TASKS.md` findings 1 and 9. At the end of run `20261115-111128` the picker prompt goes from 3,793 to 2,839 characters; the planner view is 4,626 (it had 8 events, half of them "new plan" lines).

## D-043 2026-11-15 A plan the code can read (owner's quality brief, Task 2)
What: the planner replies CHECK (did the previous EXPECT happen) / SITUATION / OBJECTIVE / PLAN / NEXT / EXPECT, ≤ 200 words, `max_tokens` 700. `planner.parse` is tolerant (missing parts empty; old three-part plans still work). NEXT in a command form (GO / TALK / EXPLORE / EXIT) is checked against the legal options with `options.resolve`; a refused NEXT is dropped and the picker sees why (no retry call: calls are scarce at 50/day, a deviation from the brief). When the picker carries out NEXT, its view says "done at decision n: continue with the plan steps". The picker sees OBJECTIVE / PLAN / NEXT, not SITUATION; the planner sees its whole previous reply. The picker may end with `REPLAN: <few words>`, which triggers a plan (ignored within 3 decisions of the last one). Triggers (`pending`, cleared only by a successful plan): picker REPLAN, new conversation, battle ended, party size changed, first visit to a map, stalled (no new cell, map or conversation for 6 decisions, so walking back and forth counts), stuck (3 decisions without moving), and every 20 decisions as a backstop (was 8).
Not done: executing NEXT without a picker call (would change the conditions of the running model comparison); a trigger for a map change our actions did not cause.
Why: brief findings 5–7.

## D-044 2026-11-15 Evidence, ruled-out guesses, game notes and a code-written story (Task 3)
What: per map, code shows "fully seen" (every remembered walkable cell has all neighbours seen), which people/objects the talk skill spoke to ("(talked)", and "nobody and nothing else is here" when fully seen), the sign nearest each door ("sign at (11,5) says …" or "not read yet: reading it tells you what this is"), and keeps up to 6 conversations per map at 300 characters (planner map lines show 300, the picker's 70). The planner may add `RULED OUT:` (last 8, shown to both roles as "Already ruled out, do not retry"), `LEARNED:` (the agent's own game notes, up to 20, numbered, shown to both roles: e.g. who the rival is, how something works, a battle lesson) and `FORGET: n`. A code-written story (confirmed milestones, first arrival at each named outdoor place, trainer battles ended with party HP, party size changes, whole party fainted) is shown to the planner (last 15). All new state fields default to empty, so old checkpoints load.
Not done: the brief's "You play as BLUE, rival RED" line (owner: the agent should learn names from the game, and the start will soon include choosing a name); per-map NOTE lines with quote checking (replaced by code facts plus the notes above, which the agent can correct with FORGET).
Why: brief findings 2–4 and 8; owner asked for a place to keep learned game knowledge.

## D-045 2026-11-15 Fewer conversation replans; GO onto a person or sign means TALK; notes reminder
What: a "new conversation" trigger waits until 3 decisions after the last plan (`planner.TALK_MIN_GAP`; it stays pending, so a row of signs is planned once, not once per sign). `options.resolve` turns `GO x y` onto a person or sign into `TALK x y` (for the picker and for the planner's NEXT) instead of refusing it; a wall is still refused. When the agent has no game notes, the planner view says so and invites a LEARNED line (format reminder only, no content).
Why: run `20261115-192856` (rotation A) spent 18 of 48 calls on plans, 11 of them after single conversations or signs; 5 NEXT lines were `GO` onto Mom, Oak or a sign and were dropped; the planner wrote no LEARNED line in 18 replies.
Note: this changes the planner's call count between rotation runs A and B–D; compare the picker on awareness (wrong building guesses, rival's house entries, invalid replies), not only on progress, or repeat A.

## D-046 2026-11-15 Why the planner fails, and fixes: settle before planning on text, quoted notes, RULED OUT required, repeats reset
Why the planner failed (rotation runs A–D): (1) it was asked as soon as any text box closed, which in cutscenes is mid-scene: 12–13 of 16–18 plans per run, two replies in A2 identical word for word because nothing had changed, and A2's wrong note "the balls do not select the starter" was written in the one overworld frame between the Pokédex page and "So! You want … SQUIRTLE?"; (2) its LEARNED notes were kept as facts with nothing behind them ("middle ball contains Bulbasaur" in C, 3×); (3) it never wrote RULED OUT although CHECK was "no" in about a third of replies; (4) the picker view said "-1 decisions ago" for a fresh plan (off by one).
What: a conversation replans only once a decision has passed with no new text (`planner.TALK_SETTLE` 2, replaces D-045's `TALK_MIN_GAP`), so a cutscene or a row of signs gets one plan after it ends. `LEARNED: <note> | because: "<quote>"`: the note is `checked` only if the quote (two words or more, case/spacing/punctuation ignored) is in a recorded conversation or sign text; the planner sees guesses marked "guess: no recorded text says this", the picker sees only checked notes. The planner prompt now requires RULED OUT when CHECK is no. "decisions ago" counts the current decision. The repeat limit's counts are cleared when a new conversation ends, so an option tried twice while a cutscene interrupted it is offered again (owner's note: the middle ball was withheld in run A and the agent took CHARMANDER).
Model choice for now: picker ling-3.2-flash with the screenshot, planner nemotron-3-ultra (rotation table in docs/MODELS.md).
