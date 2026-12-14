"""Model probe: send the exact `choose` prompt for fixed game situations to several free models,
then execute each model's pick offline from the same state to see where it leads.

    uv run python -m pokemon_agent.tools.model_probe --models a:free,b:free --out runs/model_probe/<date>

Situations are built from `newgame.state` with the agent's own skills; the planner (`plan` role) runs
once per situation and every candidate sees that same plan. Models are
called through `Models` (free-only spend guard, pacing, quota) under a temporary role `probe` that
copies the `choose` role's settings, so only the model id differs. Writes `report.md`,
`responses.jsonl` and one screenshot per situation.
"""

from __future__ import annotations

import argparse
import copy
import json
import time
from pathlib import Path

from PIL import Image

from pokemon_agent import planner
from pokemon_agent.agent import make_plan
from pokemon_agent.options import Option, execute, legal_options, resolve
from pokemon_agent.prompt import build_messages, describe, grid_image, system_prompt
from pokemon_agent.state import AgentState, journal
from pokemon_agent.runlog import RunLog
from pokemon_agent.environment import observe
from pokemon_agent.models import ModelError, Models
from pokemon_agent.runner import Runner

GOAL = "Leave the house and enter a different building"  # the M05 directed goal under study
TEXT_ONLY = {"nvidia/nemotron-3-ultra-550b-a55b:free", "nvidia/nemotron-3.5-lightning:free",
             "baidu/ernie-5.5-flash-preview:free"}  # no image input: sent the same prompt without the screenshot


def _do(runner: Runner, state: AgentState, option: Option) -> str:
    obs = observe(runner)
    state.decisions += 1
    res = execute(runner, option, runner.epoch, state.memory)
    state.history.append(f"#{state.decisions} {option.label} -> {res.reason}" + (f" ({res.steps} steps)" if res.steps else ""))
    journal(state, obs, observe(runner).nav, state.decisions, res)
    return res.reason


def build_situations(runner: Runner, newgame: Path, out: Path, models: Models, log: RunLog) -> list[dict]:
    """bedroom start → (explore up) downstairs arrival → (explore down) just outside."""
    runner.load_state(newgame)
    state = AgentState(goal=GOAL, start_map=observe(runner).nav.map_id)
    plan = [("bedroom-start", "First decision of a run: player in the bedroom, nothing explored yet.", None),
            ("downstairs-arrival", "Just came down the stairs (the spot where M05 runs bounced up and down "
             "the stairs for ~30 decisions).", Option("explore", "up")),
            ("outside", "Just walked out of the front door; other buildings are nearby.", Option("explore", "down"))]
    situations = []
    for name, desc, how in plan:
        if how is not None:
            _do(runner, state, how)
        path = out / f"{name}.state"
        path.unlink(missing_ok=True)
        runner.save_state(path)
        obs = observe(runner)
        Image.fromarray(grid_image(runner, obs, state)).save(out / f"{name}.png")
        reason = planner.reason_to_plan(state, state.decisions + 1, how is not None) or "probe"
        plan_input = planner.user_message(describe(obs, state, role="plan"), state, reason)
        make_plan(models, log, obs, state, state.decisions + 1, reason, image=grid_image(runner, obs, state),
                  rom_path=runner.rom_path)
        situations.append({"name": name, "desc": desc, "state": path, "agent": state.to_dict(),
                           "map": obs.nav.map_id, "plan_input": plan_input, "plan": state.plan})
    return situations


def probe(runner: Runner, models: Models, situation: dict, model_id: str) -> dict:
    runner.load_state(situation["state"])
    state = AgentState.from_dict(copy.deepcopy(situation["agent"]))
    obs = observe(runner)
    options = legal_options(obs, state.memory, state.start_map)
    context = describe(obs, state)
    vision = model_id not in TEXT_ONLY
    messages = build_messages(context, options, GOAL, grid_image(runner, obs, state) if vision else None)
    models.config["roles"]["probe"]["model"] = model_id
    rec = {"situation": situation["name"], "model": model_id, "vision": vision}
    try:
        reply, usage = models.call("probe", messages)
        rec |= {"reply": reply, "latency_s": usage.latency_s, "prompt_tokens": usage.prompt_tokens,
                "completion_tokens": usage.completion_tokens, "cost_usd": usage.cost_usd}
    except ModelError as e:
        return rec | {"error": str(e)[:300]}
    option, _ = resolve(reply, options, obs)
    if option is None:
        return rec | {"pick": None, "outcome": "invalid reply (agent would wait)"}
    before = obs.nav.map_id
    reason = _do(runner, state, option)
    after = observe(runner).nav
    moved = f"map {before} → map {after.map_id}" if after.map_id != before else f"stayed on map {before}"
    return rec | {"pick": option.label, "outcome": f"{reason}; {moved} at x {after.x}, y {after.y}"}


def prompt_text(runner: Runner, situation: dict) -> tuple[str, str]:
    runner.load_state(situation["state"])
    state = AgentState.from_dict(copy.deepcopy(situation["agent"]))
    obs = observe(runner)
    msgs = build_messages(describe(obs, state), legal_options(obs, state.memory, state.start_map), GOAL)
    return msgs[0]["content"], msgs[1]["content"]


def write_report(out: Path, situations: list[dict], records: list[dict], runner: Runner, plan_model: str) -> Path:
    lines = ["# Model probe: `choose` role", "",
             f"Date: {time.strftime('%Y-%m-%d %H:%M')}. Goal in every prompt: \"{GOAL}\" (M05 directed test).",
             "Each model got the exact prompt the agent sends (screenshot attached unless the model is text-only), "
             "with the `choose` role's settings (max_tokens, reasoning off). Its pick was then executed from the "
             "same saved state, so **Outcome** is what that choice actually does in the game. All calls $0 (free models).",
             "", f"Choose system prompt (same for all):\n\n> {system_prompt(GOAL)}", "",
             f"Planner system prompt (`plan` role, {plan_model}):\n\n> " + planner.system_prompt(GOAL).replace("\n", "\n> "), ""]
    for sit in situations:
        _, user = prompt_text(runner, sit)
        lines += [f"## {sit['name']}", "", sit["desc"], "", f"![{sit['name']}]({sit['name']}.png)", "",
                  "Planner input (verbatim):", "", "```", sit["plan_input"], "```", "",
                  "Planner reply:", "", "```", sit["plan"] or "(no plan: planner call failed)", "```", "",
                  "Choose user message (text part, verbatim; the screenshot above is attached):", "", "```", user, "```", "",
                  "| Model | Image | Reply | Pick | Outcome | Latency | Tokens in/out |", "|---|---|---|---|---|---|---|"]
        for r in (x for x in records if x["situation"] == sit["name"]):
            if "error" in r:
                lines.append(f"| `{r['model']}` | {'yes' if r['vision'] else 'no'} | error: {r['error'][:120]} | | | | |")
                continue
            reply = " ".join(r["reply"].split()).replace("|", "/")
            lines.append(f"| `{r['model']}` | {'yes' if r['vision'] else 'no'} | {reply[:300]} | {r.get('pick') or '—'} "
                         f"| {r['outcome']} | {r['latency_s']:.1f}s | {r['prompt_tokens']}/{r['completion_tokens']} |")
        lines.append("")
    path = out / "report.md"
    path.write_text("\n".join(lines) + "\n")
    return path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="model_probe")
    ap.add_argument("--rom", type=Path, default=Path("roms/pokemon_blue.gb"))
    ap.add_argument("--state", type=Path, default=Path("fixtures/states/newgame.state"))
    ap.add_argument("--config", type=Path, default=Path("config/models.toml"))
    ap.add_argument("--models", required=True, help="comma-separated :free model ids")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    models = Models.from_files(args.config)
    models.config["roles"]["probe"] = copy.deepcopy(models.config["roles"]["choose"]) | {"fallback": []}
    ids = [m.strip() for m in args.models.split(",") if m.strip()]
    records = []
    with Runner.open(args.rom) as runner:
        log = RunLog(args.out, {"label": "MODEL-PROBE"}, run_id="planner-log")
        situations = build_situations(runner, args.state, args.out, models, log)
        with open(args.out / "responses.jsonl", "w") as f:
            for sit in situations:
                for model_id in ids:
                    for _ in range(args.repeats):
                        rec = probe(runner, models, sit, model_id)
                        print(json.dumps({k: rec.get(k) for k in ("situation", "model", "pick", "outcome", "error")}),
                              flush=True)
                        f.write(json.dumps(rec) + "\n")
                        records.append(rec)
        print(write_report(args.out, situations, records, runner, models.model_for("plan")[1]))
    for sit in situations:
        sit["state"].unlink(missing_ok=True)  # emulator states are not kept with the probe output
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
