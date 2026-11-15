import json

import pytest

from fakes import FakeEmulator
from pokemon_agent import checkpoint
from pokemon_agent.options import Option, _pick_key
from pokemon_agent.state import AgentState
from pokemon_agent.runner import Runner


def _runner(sha="abc"):
    return Runner(FakeEmulator(), rom_sha1=sha)


def _state():
    st = AgentState(goal="g")
    st.memory.map(38).visited.add((3, 6))
    st.memory.map(38).warps[(7, 1, "right")] = (37, 7, 1)
    st.history.append("explore up -> scene_transition")
    st.picks[_pick_key(("overworld", 38, 3, 6), Option("warp", target=(7, 1, "right", 37)))] = 2
    st.start_map, st.decisions = 38, 5
    return st


def test_write_then_load_restores_emulator_and_agent(tmp_path):
    r = _runner()
    r.wait(10)
    path = checkpoint.write(tmp_path, "c1", r, _state().to_dict(), {"cumulative": {"steps_confirmed": 7}})
    assert sorted(p.name for p in path.iterdir()) == sorted(checkpoint.FILES + ("manifest.json",))
    assert json.loads((path / "runtime.json").read_text())["frame_count"] == 10

    r2 = _runner()
    epoch = r2.epoch
    agent, metrics, runtime = checkpoint.load(path, r2)
    assert r2.capture().frame_count == 10 and r2.epoch == epoch + 1
    st = AgentState.from_dict(agent)
    assert st.to_dict() == _state().to_dict()
    assert st.picks == _state().picks  # tuple keys survive JSON
    assert metrics["cumulative"]["steps_confirmed"] == 7


def test_never_overwrites(tmp_path):
    r = _runner()
    checkpoint.write(tmp_path, "c1", r, {}, {})
    with pytest.raises(FileExistsError):
        checkpoint.write(tmp_path, "c1", r, {}, {})


def test_incomplete_checkpoint_is_refused(tmp_path):
    path = checkpoint.write(tmp_path, "c1", _runner(), {}, {})
    (path / "manifest.json").unlink()
    r = _runner()
    with pytest.raises(checkpoint.CheckpointError, match="incomplete"):
        checkpoint.load(path, r)
    assert r.capture().frame_count == 0  # nothing was loaded


def test_rom_mismatch_is_refused(tmp_path):
    path = checkpoint.write(tmp_path, "c1", _runner("abc"), {}, {})
    with pytest.raises(checkpoint.CheckpointError, match="ROM"):
        checkpoint.load(path, _runner("other"))


def test_stale_action_rejected_after_restore(tmp_path):
    r = _runner()
    ref_epoch = r.epoch
    path = checkpoint.write(tmp_path, "c1", r, {}, {})
    checkpoint.load(path, r)
    res = r.press("a", epoch=ref_epoch)
    assert res.rejected and res.inputs == () and res.frames == 0


def test_agent_state_dict_is_a_snapshot():
    st = _state()
    d = st.to_dict()
    st.history.append("later")
    st.milestones.append({"x": 1})
    assert d["history"] == ["explore up -> scene_transition"] and d["milestones"] == []
