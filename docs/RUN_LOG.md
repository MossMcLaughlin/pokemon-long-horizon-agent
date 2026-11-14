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
