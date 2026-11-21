"""Coordinator: observe -> (plan when something changed) -> offer legal options -> choose -> validate -> execute.

One `choose` call per decision over a small legal option list. In the overworld the
options include multi-step skills (go to a visible cell, explore a direction, take a known
exit), so the model is not consulted per tile. Code keeps the factual memory (map links,
event journal, recent actions); the `plan` role (planner.py) keeps the chain of thought.
The model's reply is a proposal; the coordinator validates it and the controller
rejects anything from a stale epoch.
"""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import replace

from pokemon_agent import benchmark, goals, journey, planner
from pokemon_agent.environment import Observation, observe
from pokemon_agent.models import CallBudgetExhausted, ModelError, Models, SpendRefused, image_part
from pokemon_agent.options import (REPEAT_LIMIT, Option, execute, legal_options, parse_replan,
                                   pick_key, resolve)
from pokemon_agent.prompt import build_messages, grid_image, sections, sizes
from pokemon_agent.rom_profile import location, place_text, read_party_count
from pokemon_agent.runlog import RunLog
from pokemon_agent.runner import Runner
from pokemon_agent.state import (AgentState, end_talk, journal, note_changes, note_result, note_screen,
                                 sign_reads)

MAX_CONSECUTIVE_MODEL_ERRORS = 3
STOP_FILE = "STOP"  # `touch runs/<id>/STOP` ends a run between decisions, with its end checkpoint and video
SCREEN_STUCK_MODES = ("naming", "menu", "choice", "unknown")  # screens a picker can get lost in (not battle/text)
SCREEN_STUCK_AFTER = 12  # decisions on the same such screen before the planner is asked about it
TRANSITION_AUTO_WAITS = 3  # a blank, fading or unreadable screen: wait this many decisions in a row before asking
DIRECTED_LABEL = "TARGETED-AUTONOMY-TEST"  # the only episode type allowed a goal other than GOAL


def read_note(option: Option, state: AgentState, map_id: int) -> Option:
    """A sign read twice or more says so on its option, which the planner's next move quotes too (RUN010: the Route 1
    sign was read 32 times, mostly because the plan kept naming it)."""
    if option.kind == "talk" and option.arg == "sign" and (k := sign_reads(state, map_id, option.target)) >= 2:
        return replace(option, note=f"{option.note} (read {k} times already: the same text each time)".strip())
    return option


def planned_option(state: AgentState, options: list, obs, memory) -> Option | None:
    """The plan's current move as the option that carries it out here, or None (no move, or not possible here)."""
    now = state.plan_parts.get("now")
    if not now or "answer" not in now:
        return None
    option, _ = resolve(now["answer"], options, obs, memory)
    return option


RESUME_WITHIN = 40  # decisions a cut-short walk stays worth resuming (a wild battle takes ~5-25)
RESUME_TIMES = 3  # resumes of the same walk in a row; the 4th battle on it leaves the choice to the models
HARD_TRIGGERS = ("item", "replan", "talk", "battle", "party", "new_map")  # these still go to the planner first


def walk_cut_short(state: AgentState, option: Option, res, obs, n: int) -> list | None:
    """`state.resume` after decision `n`: a walk to a cell that a wild battle stopped is remembered, kept through the
    battle's own decisions, dropped by any other overworld action (D-109)."""
    if option.kind in ("go", "talk", "face") and option.target and res.reason in ("battle_started", "mode_battle"):
        key = [option.kind, option.arg, *option.target[:2]]
        times = state.resume[6] + 1 if state.resume and state.resume[1:5] == key else 1
        return [obs.nav.map_id, *key, n, times] if times <= RESUME_TIMES else None
    return None if obs.mode == "overworld" else state.resume


def resumed_walk(state: AgentState, options: list, obs, n: int, pending: dict) -> Option | None:
    """The walk a wild battle cut short, to carry on now without a model call, or None. RUN011 session 6: three
    "GO 1 14" (115 steps through the forest's grass) each stopped at a wild battle; the stall and goal triggers that
    had built up during the walk then replanned, and the picker went elsewhere every time."""
    r = state.resume
    if (not r or obs.mode != "overworld" or obs.nav.status != "current" or r[0] != obs.nav.map_id
            or n - r[5] > RESUME_WITHIN or (obs.nav.x, obs.nav.y) == (r[3], r[4])
            or any(k in pending for k in HARD_TRIGGERS)):
        return None
    if r[1] == "go":
        return Option("go", target=(r[3], r[4]), note="(continues the walk a wild battle cut short)")
    return next((o for o in options if [o.kind, o.arg, *o.target[:2]] == r[1:5]), None)


RETURN_GRACE = 3  # decisions after arriving on a map during which the exit straight back is not offered


def offered(options: list, picks, spot: tuple, state: AgentState, obs) -> list:
    """Overworld options minus those already picked REPEAT_LIMIT times here without getting anywhere new, and minus
    the exit back to the map just left during the first RETURN_GRACE decisions here (RUN011: on Route 2 the picker
    said "I need to return to Viridian City to continue toward Route 2" and crossed back ~20 times). The plan's
    current move stays offered (RUN005: entering the lab was withheld when the planner had sent it there)."""
    planned, _ = planner.next_option(planner.current_cmd(state), options, obs, state.memory)
    came = state.arrived
    just_came = bool(came) and came[0] == obs.nav.map_id and state.decisions + 1 - came[2] <= RETURN_GRACE

    def back(o: Option) -> bool:
        return just_came and o.kind == "warp" and o.target[3] == came[1]

    return [o for o in options if (picks[pick_key(spot, o)] < REPEAT_LIMIT and not back(o)) or o == planned] or options


def choose(models: Models, log: RunLog, obs: Observation, options: list[Option], state: AgentState,
           step: int = 0, observers=(), withheld: list[str] = (), image=None) -> tuple[Option | None, str]:
    """Ask the `choose` role; one retry on a malformed reply. Returns (option or None, last reply).

    With `vision = true` on the role, the screenshot with grid is attached (allowed by A2).
    """
    parts = sections(obs, state, "choose", withheld)
    context = "\n".join(text for _, text in parts)
    messages = build_messages(context, options, state.goal,
                              image if models.config["roles"]["choose"].get("vision") else None,
                              models.reply_limit("choose"))
    for ob in observers:
        ob.thinking(step, obs.mode, context, [o.label for o in options], models.model_for("choose")[1])
    for attempt in (1, 2):
        reply, usage = models.call("choose", messages)
        count_usage(log, "choose", usage)
        log.event("model_call", reply=reply[:300], sections=sizes(parts), **usage.__dict__)
        option, why = resolve(reply, options, obs, state.memory)
        now = (state.plan_parts or {}).get("now") or {}
        if option is None and why.startswith("Give the cell") and now.get("answer", "").startswith("ANSWER: GO"):
            option, why = resolve(now["answer"], options, obs, state.memory)  # "GO x y" without a cell: the plan's GO
        for ob in observers:
            ob.chose(step, reply, option.label if option is not None else None, usage)
        if option is not None:
            return option, reply
        log.count("invalid_replies")
        log.event("invalid_reply", attempt=attempt, why=why, detail=reply[:200])
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": f"{why} End your reply with ANSWER: and a number from 1 to "
                      f"{len(options)} (or ANSWER: GO x y with a cell visible on the grid)."}]
    return None, reply


def make_plan(models: Models, log: RunLog, obs: Observation, state: AgentState, n: int, reason: str,
              observers=(), image=None, rom_path=None, options=()) -> bool:
    """Ask the `plan` role for SITUATION / PLAN / NEXT; keep the previous plan if it fails.
    With the ROM's path, the planner also gets the Town Map places near the current one (A13)."""
    here = (obs.nav.x, obs.nav.y) if obs.nav.status == "current" else None
    parts = planner.extra_sections(state, reason, planner.nearby_places(rom_path, obs.place),
                                   state.memory.sketch(obs.nav.map_id, here) if here else "")
    parts = parts[:1] + sections(obs, state, "plan") + parts[1:]  # why first, the planner's extras last
    text = "\n\n".join(t for _, t in parts)
    content = ([{"type": "text", "text": text}, image_part(image)]
               if image is not None and models.config["roles"]["plan"].get("vision") else text)
    messages = [{"role": "system", "content": planner.system_prompt(state.goal, models.reply_limit("plan"))}, {"role": "user", "content": content}]
    try:
        reply, usage = models.call("plan", messages)
    except (SpendRefused, CallBudgetExhausted):
        raise
    except ModelError as e:  # keep the previous plan; retry after planner.RETRY_AFTER decisions
        log.count("plan_errors")
        log.event("plan_error", detail=str(e)[:300])
        state.plan_failed_at = n
        return False
    log.count("plan_calls")
    if usage.cut_off:
        log.count("plan_cut_off")
    count_usage(log, "plan", usage)
    log.event("model_call", reply=reply[:2000], trigger=reason, sections=sizes(parts), **usage.__dict__)
    if reply.strip():
        state.plan, state.plan_at, state.plan_mark = planner.clean(reply), n, planner.progress_mark(state)
        parts = planner.parse(reply)
        planner.apply_notes(state, parts, n, obs.nav.map_id)
        goals.apply(state, parts["goals"], n, cut_off=usage.cut_off)
        parts["moves"] = planner.moves(parts)
        parts["cut_off"] = usage.cut_off  # shown with the plan next time, so the planner writes less
        state.plan_parts, state.move_at = parts, 0
        first = planner.current_move(state, list(options), obs, state.memory)
        if first and "why" in first:
            log.event("plan_next_refused", next=first["cmd"], why=first["why"])
            planner.note_refused(state, first["cmd"], first["why"], n)
        for ob in observers:
            ob.planned(n, reason, state.plan)
    return True


def count_usage(log: RunLog, role: str, usage) -> None:
    """Per-call numbers for the official run statistics (benchmark.snapshot)."""
    log.count("model_calls")
    log.count(f"calls_{role}")
    log.count("model_tokens", (usage.prompt_tokens or 0) + (usage.completion_tokens or 0))
    log.count("prompt_tokens", usage.prompt_tokens or 0)
    log.count("completion_tokens", usage.completion_tokens or 0)
    log.count("cost_usd", float(usage.cost_usd or 0.0))
    if usage.skipped:  # answered by a fallback model
        log.count("fallback_answers")


def run_episode(runner: Runner, models: Models, log: RunLog, max_actions: int,
                state: AgentState | None = None, goal: str | None = None, observers=(), on_checkpoint=None,
                counters_before: dict | None = None) -> dict:
    """Run up to `max_actions` decisions. `state` (new if None) is updated in place, so the
    caller can checkpoint it afterwards together with the emulator. `on_checkpoint(tag)` is
    called at a safe boundary when code confirms a milestone (benchmark.check)."""
    state = state if state is not None else AgentState()
    if goal is not None:
        state.goal = goal
    memory, history, picks = state.memory, state.history, state.picks
    if state.start_map is None:
        state.start_map = observe(runner).nav.map_id
    party_seen = read_party_count(runner)
    model_errors = waits = same_screen = 0
    last_mode = None
    pending: dict = {}  # planner triggers seen since the last plan (planner.reason_to_plan)
    evidence_seen = state.evidence[-1] if state.evidence else None
    first = state.decisions + 1
    for n in range(first, state.decisions + max_actions + 1):
        if (log.dir / STOP_FILE).exists():  # the owner asked the run to end: a safe boundary, end checkpoint follows
            return log.close("stopped", "stop file")
        started = time.monotonic()
        obs = observe(runner)
        note_screen(state, obs, n)
        if obs.nav.status == "current":
            journey.note_visit(state, obs.nav.map_id, n)
        for mid in memory.maps:  # every map walked on, including those from a resumed checkpoint (A13)
            if mid not in state.places and (text := place_text(location(runner.rom_path, mid), mid)):
                state.places[mid] = text
        party = read_party_count(runner)
        note_changes(state, obs, n, party, party_seen, pending)
        if party != party_seen:
            log.event("party_count_changed", before=party_seen, after=party, decision=n)
            party_seen = party
        if state.evidence and state.evidence[-1] is not evidence_seen:  # code wrote new evidence (battle, bag, text)
            evidence_seen = state.evidence[-1]
            log.event("evidence", decision=n, text=evidence_seen["text"])
            picks.clear()  # a new item or battle result can make an old door worth taking again
        if obs.mode not in ("dialogue", "choice", "transition") and end_talk(state, n - 1, obs.nav.map_id):
            if state.last_talk["times"] == 1:  # a repeat says nothing new: no replan
                pending["talk"] = "a new conversation just ended (read it: it may change the plan)"
                picks.clear()  # something new happened: earlier repeats no longer mean "this gets nowhere"
        spot = (obs.mode, obs.nav.map_id, obs.nav.x, obs.nav.y)
        all_options = [read_note(o, state, obs.nav.map_id) for o in legal_options(obs, memory, state.start_map)]
        options = all_options
        if obs.mode == "overworld":  # dialogue/menus legitimately repeat the same option in place
            options = offered(all_options, picks, spot, state, obs)
        withheld = [o.label for o in all_options if o not in options]
        if withheld:
            log.count("options_withheld", len(withheld))
        try:
            image = grid_image(runner, obs, state)
            same_screen = same_screen + 1 if obs.mode == last_mode else 0
            last_mode = obs.mode
            walk = resumed_walk(state, all_options, obs, n, pending) if n != first else None
            why = (None if walk is not None else  # the walk first: the planner's stall triggers wait until it ends
                   planner.reason_to_plan(state, n, pending, resumed=n == first and state.plan != "")
                   if obs.mode == "overworld" else
                   f"you have been on the same {obs.mode} screen for {same_screen} decisions: say how to finish it"
                   if obs.mode in SCREEN_STUCK_MODES and same_screen >= SCREEN_STUCK_AFTER
                   and n - state.plan_at >= SCREEN_STUCK_AFTER else None)
            if "plan" not in models.config["roles"]:
                why = None  # no role: no planner
            planned_now = bool(why) and make_plan(models, log, obs, state, n, why, observers, image,
                                                  runner.rom_path, all_options)
            if planned_now:
                pending.clear()  # on failure the reasons stay, for the retry
            # the plan's current move, as the option or answer that carries it out here; walking moves mean nothing
            # in a battle or a menu, so none is shown there
            state.plan_parts["now"] = (planner.current_move(state, options, obs, memory) if obs.mode == "overworld"
                                       else None)
            waits = waits + 1 if obs.mode in ("transition", "unknown") else 0
            direct = planned_option(state, options, obs, memory) if planned_now and obs.mode == "overworld" else None
            if waits and waits <= TRANSITION_AUTO_WAITS:  # fading or still being drawn: nothing to decide yet, no call
                option, reply = Option("wait"), ""
            elif walk is not None:
                option, reply = walk, ""
                log.count("walks_resumed")
                log.event("walk_resumed", decision=n, action=walk.label, times=state.resume[6])
                for ob in observers:
                    ob.thinking(n, obs.mode, f"Position: map {obs.nav.map_id}, x {obs.nav.x}, y {obs.nav.y}\n"
                                "(no model call: carries on the walk a wild battle cut short)", [walk.label], "code")
                    ob.chose(n, "the walk a battle cut short", walk.label, None)
            elif direct is not None:  # the planner chose this move from this same screen just now: no picker call
                option, reply = direct, ""
                log.count("plan_moves_direct")
                log.event("plan_move_direct", decision=n, action=direct.label)
                for ob in observers:
                    ob.thinking(n, obs.mode, f"Position: map {obs.nav.map_id}, x {obs.nav.x}, y {obs.nav.y}\n"
                                "(no picker call: the planner's next move, planned at this decision)",
                                [direct.label], "planner")
                    ob.chose(n, "the planner's next move", direct.label, None)
            else:
                option, reply = (choose(models, log, obs, options, state, n, observers, withheld, image)
                                 if len(options) > 1 else (options[0], ""))
            model_errors = 0
        except (SpendRefused, CallBudgetExhausted) as e:
            log.event("error", detail=str(e))
            return log.close("stopped", type(e).__name__)
        except ModelError as e:
            model_errors += 1
            log.count("model_errors")
            log.event("model_error", detail=str(e))
            if model_errors >= MAX_CONSECUTIVE_MODEL_ERRORS:
                return log.close("stopped", "model_errors")
            continue  # no game input was sent for this decision
        if (report := parse_replan(reply)) and n - state.plan_at >= planner.REPLAN_MIN_GAP:
            pending["replan"] = f"the action picker reports (its view, not a fact): {report}"
        if option is None:
            log.count("recoveries")
            option = Option("wait")

        picks[pick_key(spot, option)] += 1
        state.decisions = n
        res = execute(runner, option, obs.ref[0], memory)
        moves_left = len(state.plan_parts.get("moves", [])) - state.move_at
        note_result(state, option, res, obs, n)
        state.resume = walk_cut_short(state, option, res, obs, n)
        if moves_left == 1 and state.move_at == len(state.plan_parts.get("moves", [])):
            pending["moves"] = "every move of your plan has been carried out: what next?"
        log.count("actions_attempted")
        log.count("frames", res.frames)
        log.count("steps_confirmed", res.steps)
        log.count("map_transitions", res.map_changes)
        if res.termination == "rejected":
            log.count("rejected")
        log.event("action", mode=obs.mode, action=option.label, termination=res.termination, reason=res.reason,
                  frames=res.frames, inputs=len(res.inputs), steps=res.steps, pages=list(res.pages))
        history.append(f"#{n} {option.short} -> {res.reason}" + (f" ({res.steps} steps)" if res.steps else "")
                       + (f" [{res.pages[0]}]" if res.pages else ""))
        if journal(state, obs, observe(runner).nav, n, res) and memory.map(state.arrived[0]).arrivals <= 1:
            pending["new_map"] = "arrived on a map for the first time"  # revisits wait for the other triggers
        for ob in observers:
            ob.outcome(n, option.label, history[-1].split(" -> ", 1)[1], dict(log.counters))
        log.count("wall_ms", int((time.monotonic() - started) * 1000))
        totals = dict(Counter(counters_before or {}) + Counter(log.counters))
        for rec in benchmark.check(state, observe(runner), n, totals):  # code-checked milestones: no model call
            state.events.append(f"#{n} milestone (checked by code): {rec['title']}")
            if on_checkpoint is not None:
                try:
                    rec["checkpoint"] = str(on_checkpoint(f"b-{rec['id']}"))
                except OSError as e:
                    rec["checkpoint"], rec["checkpoint_error"] = None, str(e)
            log.milestone(rec)
        del state.events[:-50]  # the journal and the action history keep their last 50 entries
        del history[:-50]
        if res.termination == "emulator_stopped":
            return log.close("stopped", "emulator_stopped")
    return log.close("budget_exhausted", "max_actions")
