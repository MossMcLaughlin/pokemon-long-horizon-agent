from pokemon_agent.runlog import RunLog
from pokemon_agent.tools.summarize_run import summarize


def test_runlog_and_summary(tmp_path):
    log = RunLog(tmp_path, {"label": "SCRIPTED/REGRESSION"}, run_id="r1")
    log.event("model_call", prompt_tokens=10, completion_tokens=2, cost_usd=0.0)
    log.event("model_call", prompt_tokens=5, completion_tokens=1, cost_usd=None)
    log.event("action", mode="overworld", action="step up", termination="completed", reason="position_changed")
    log.event("invalid_reply", detail="banana")
    log.count("actions_attempted")
    summary = log.close("budget_exhausted", "max_actions")
    assert summary["counters"] == {"actions_attempted": 1}
    text = summarize(tmp_path / "r1")
    assert "label SCRIPTED/REGRESSION" in text and "model calls 2 | tokens 18" in text
    assert "(+1 unknown)" in text and "invalid_reply: banana" in text and "step up -> completed:position_changed" in text
