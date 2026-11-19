"""Agent loop on the real ROM with a scripted fake model. Run with `uv run pytest -q -m rom`."""

import re
from pathlib import Path

import pytest

from pokemon_agent.agent import run_episode
from pokemon_agent.fixtures.setup_newgame import setup_newgame
from pokemon_agent.models import Models
from pokemon_agent.runlog import RunLog
from pokemon_agent.runner import Runner
from pokemon_agent.tools.summarize_run import summarize

ROM = Path(__file__).resolve().parent.parent / "roms" / "pokemon_blue.gb"
pytestmark = [pytest.mark.rom, pytest.mark.skipif(not ROM.exists(), reason="ROM not present")]
CONFIG = {
    "budget": {"max_spend_usd": 0, "max_calls_per_run": 50, "requests_per_minute": 0},
    "providers": {"p": {"kind": "openai_compatible", "base_url": "http://fake/v1", "api_key_env": ""}},
    "roles": {"choose": {"provider": "p", "model": "fake/m:free"}},
}


class ScriptedModel:
    """Picks 'step right' when offered; the first reply is garbage to exercise the retry."""

    pattern = r"(\d+)\. step right"

    def __init__(self):
        self.n = 0

    def post(self, url, headers, body, timeout):
        self.n += 1
        prompt = body["messages"][1]["content"]
        m = re.search(self.pattern, prompt)
        text = "banana" if self.n == 1 else (m.group(1) if m else "1")
        return 200, {}, {"choices": [{"message": {"content": text}}],
                         "usage": {"prompt_tokens": 50, "completion_tokens": 1, "cost": 0}}


def test_agent_loop_with_scripted_model(tmp_path):
    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        models = Models(CONFIG, transport=ScriptedModel(), sleep=lambda s: None)
        log = RunLog(tmp_path / "runs", {"label": "SCRIPTED/REGRESSION"}, run_id="t")
        summary = run_episode(r, models, log, max_actions=4)
    c = summary["counters"]
    assert summary["status"] == "budget_exhausted"
    assert c["actions_attempted"] == 4 and c["model_calls"] == 5 and c["invalid_replies"] == 1
    assert c["steps_confirmed"] == 2  # turn, x3->4, x4->5, then the plant blocks
    assert "rejected" not in c
    text = summarize(tmp_path / "runs" / "t")
    assert "step right -> completed:turn_only" in text


def test_a_stop_file_ends_the_run_between_decisions(tmp_path):
    """TEST-FREE2 was stopped with Ctrl-C once its goal was met: no end checkpoint, and the video encode was cut."""
    from pokemon_agent.agent import STOP_FILE
    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        models = Models(CONFIG, transport=ScriptedModel(), sleep=lambda s: None)
        log = RunLog(tmp_path / "runs", {"label": "SCRIPTED/REGRESSION"}, run_id="t")
        (log.dir / STOP_FILE).touch()
        summary = run_episode(r, models, log, max_actions=4)
    assert (summary["status"], summary["reason"]) == ("stopped", "stop file")
    assert "actions_attempted" not in summary["counters"]


class ExplorerModel(ScriptedModel):
    """Always explores up when offered, otherwise the first option; no garbage replies."""

    pattern = r"(\d+)\. explore up"

    def post(self, url, headers, body, timeout):
        self.n += 1  # skip the garbage first reply
        return super().post(url, headers, body, timeout)


def test_agent_explores_with_fewer_model_calls_than_steps(tmp_path):
    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        models = Models(CONFIG, transport=ExplorerModel(), sleep=lambda s: None)
        log = RunLog(tmp_path / "runs", {"label": "SCRIPTED/REGRESSION"}, run_id="e")
        summary = run_episode(r, models, log, max_actions=3)
    c = summary["counters"]
    assert c["steps_confirmed"] > c["model_calls"] >= 1
    assert "explore up" in summarize(tmp_path / "runs" / "e")


def test_recording_and_transcript(tmp_path):
    from pokemon_agent.recording import Recorder, TranscriptObserver, VideoObserver

    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        models = Models(CONFIG, transport=ExplorerModel(), sleep=lambda s: None)
        log = RunLog(tmp_path / "runs", {"label": "SCRIPTED/REGRESSION"}, run_id="v")
        rec = Recorder(log.dir / "video", "SCRIPTED/REGRESSION | goal: test")
        r.frame_sink = rec.add_frame
        transcript = TranscriptObserver(log.dir / "transcript.md", "test")
        run_episode(r, models, log, max_actions=2, observers=[transcript, VideoObserver(rec)])
        transcript.close()
        frames = list((log.dir / "video" / "frames").glob("*.png"))
        assert len(frames) >= 5 and len(frames) == len(rec.entries)  # identical frames are merged
        out = rec.close()
    if out.name == "video.mp4":
        assert out.stat().st_size > 0 and not (log.dir / "video" / "frames").exists()
    else:
        assert out.name == "make_video.sh" and (log.dir / "video" / "frames.txt").exists()
    text = (log.dir / "transcript.md").read_text()
    assert "## Decision 1" in text and "explore up" in text and "Result:" in text


class AlwaysFour(ScriptedModel):
    """Position-biased model like the one in M05 attempt 3: always answers '4'."""

    def post(self, url, headers, body, timeout):
        return 200, {}, {"choices": [{"message": {"content": "4"}}],
                         "usage": {"prompt_tokens": 50, "completion_tokens": 1, "cost": 0}}


def test_progress_monitor_breaks_position_bias_ping_pong(tmp_path):
    """Regression for M05 attempt 3: a model that always picks option 4 must not bounce
    through the same exit forever; options picked twice from one spot are withheld."""
    import json

    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        models = Models(CONFIG, transport=AlwaysFour(), sleep=lambda s: None)
        log = RunLog(tmp_path / "runs", {"label": "SCRIPTED/REGRESSION"}, run_id="p")
        summary = run_episode(r, models, log, max_actions=30)
    events = [json.loads(x) for x in (tmp_path / "runs" / "p" / "events.jsonl").read_text().splitlines()]
    actions = [e["action"] for e in events if e["kind"] == "action"]
    longest = run = 0
    for a in actions:
        run = run + 1 if a.startswith("take known exit") else 0
        longest = max(longest, run)
    assert summary["counters"].get("options_withheld", 0) > 0
    assert longest <= 4  # at most REPEAT_LIMIT picks from each of the two stair spots in a row


def test_r12_checkpoint_restore_resumes_coherently(tmp_path):
    """Run 3 decisions, checkpoint, run 3 more; a restore from the checkpoint into a fresh
    emulator must reach the same position and the same memory with the same model."""
    from pokemon_agent import checkpoint
    from pokemon_agent.state import AgentState
    from pokemon_agent.environment import observe

    def tail(r, state, run_id):
        models = Models(CONFIG, transport=ExplorerModel(), sleep=lambda s: None)
        run_episode(r, models, RunLog(tmp_path / "runs", {}, run_id=run_id), max_actions=3, state=state)
        return observe(r).nav, state.to_dict()

    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        state = AgentState()
        models = Models(CONFIG, transport=ExplorerModel(), sleep=lambda s: None)
        run_episode(r, models, RunLog(tmp_path / "runs", {}, run_id="a"), max_actions=3, state=state)
        ckpt = checkpoint.write(tmp_path / "ck", "a-end", r, state.to_dict(), {"cumulative": {}})
        stale_epoch = r.epoch
        nav_direct, mem_direct = tail(r, state, "b")

    with Runner.open(ROM) as r2:
        agent_d, _, _ = checkpoint.load(ckpt, r2)
        assert r2.press("a", epoch=stale_epoch).rejected  # pre-restore epoch is stale
        restored = AgentState.from_dict(agent_d)
        assert restored.decisions == 3
        nav_resumed, mem_resumed = tail(r2, restored, "c")

    assert nav_direct.status == "current" and nav_resumed == nav_direct
    assert mem_resumed == mem_direct


def test_go_to_visible_stairs_and_doorway(tmp_path):
    """GO to a seen cell walks straight there: bedroom stairs (7,1) changes the map; downstairs,
    the cell past the doormat leaves the house."""
    from pokemon_agent.environment import observe
    from pokemon_agent.memory import SpatialMemory
    from pokemon_agent.navigation import go_to

    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        mem = SpatialMemory()
        start = observe(r).nav.map_id
        res = go_to(r, mem, (7, 1))
        assert res.reason == "scene_transition" and observe(r).nav.map_id != start
        assert res.steps <= 9  # direct: 4 right + 5 up, vs 14 for explore up
        downstairs = observe(r).nav.map_id
        res = go_to(r, mem, (3, 7))  # the doormat (resolve turns "GO 3 8", the wall below it, into this)
        assert observe(r).nav.map_id not in (start, downstairs)


class PlannerAndPicker(ExplorerModel):
    """The planner's NEXT is "EXPLORE up"; the picker (another model id) explores up when asked."""

    def post(self, url, headers, body, timeout):
        if body["model"] == "fake/plan:free":
            self.plans = getattr(self, "plans", 0) + 1
            text = ("CHECK: yes\nSITUATION: bedroom\nOBJECTIVE: leave\nPLAN:\n1. EXPLORE up\nNEXT: EXPLORE up\n"
                    "EXPECT: see more\nGOALS:\n- active: Leave the house")
            return 200, {}, {"choices": [{"message": {"content": text}}],
                             "usage": {"prompt_tokens": 50, "completion_tokens": 30, "cost": 0}}
        self.picks = getattr(self, "picks", 0) + 1
        return super().post(url, headers, body, timeout)


def test_the_planners_next_move_is_carried_out_without_a_picker_call(tmp_path):
    """RUN009/RUN010: every plan was followed by a picker call on the same screen, mostly repeating NEXT (~100 calls
    of 400 in RUN010)."""
    import json
    config = CONFIG | {"roles": CONFIG["roles"] | {"plan": {"provider": "p", "model": "fake/plan:free"}}}
    model = PlannerAndPicker()
    with Runner.open(ROM) as r:
        setup_newgame(r, tmp_path / "ng.state")
        models = Models(config, transport=model, sleep=lambda s: None)
        log = RunLog(tmp_path / "runs", {"label": "SCRIPTED/REGRESSION"}, run_id="d")
        summary = run_episode(r, models, log, max_actions=1)
    events = [json.loads(x) for x in (tmp_path / "runs" / "d" / "events.jsonl").read_text().splitlines()]
    first = next(e for e in events if e["kind"] == "action")
    assert first["action"].startswith("explore up") and summary["counters"]["plan_moves_direct"] == 1
    assert model.plans == 1 and getattr(model, "picks", 0) == 0
