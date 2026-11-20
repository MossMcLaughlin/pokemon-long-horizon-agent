"""Model adapter tests with a fake transport (no network)."""

import pytest

from pokemon_agent.models import CallBudgetExhausted, ModelError, Models, SpendRefused, load_env_file


def config(model="vendor/m:free", max_calls=5, rpm=0, spend=0):
    return {
        "budget": {"max_spend_usd": spend, "max_calls_per_run": max_calls, "requests_per_minute": rpm},
        "providers": {"p": {"kind": "openai_compatible", "base_url": "https://x/api/v1", "api_key_env": "K"}},
        "roles": {"choose": {"provider": "p", "model": model}},
    }


def ok(text="2", cost=0.0):
    return 200, {}, {"choices": [{"message": {"content": text}}],
                     "usage": {"prompt_tokens": 10, "completion_tokens": 1, "cost": cost}}


class FakeTransport:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def post(self, url, headers, body, timeout):
        self.requests.append((url, headers, body))
        return self.responses.pop(0)


def models(transport, **kw):
    sleeps = []
    m = Models(config(**kw), env={"K": "secret"}, transport=transport, clock=lambda: 0.0, sleep=sleeps.append)
    return m, sleeps


def test_call_returns_text_and_usage():
    t = FakeTransport(ok("3"))
    m, _ = models(t)
    text, usage = m.call("choose", [{"role": "user", "content": "hi"}])
    assert text == "3" and usage.model == "vendor/m:free" and usage.cost_usd == 0.0
    assert usage.cost_source == "reported" and usage.attempts == 1
    url, headers, body = t.requests[0]
    assert url == "https://x/api/v1/chat/completions" and headers["Authorization"] == "Bearer secret"


def test_paid_model_refused_before_any_request():
    t = FakeTransport()
    m, _ = models(t, model="vendor/paid")
    with pytest.raises(SpendRefused):
        m.call("choose", [])
    assert t.requests == []


def test_call_budget():
    t = FakeTransport(ok(), ok())
    m, _ = models(t, max_calls=1)
    m.call("choose", [])
    with pytest.raises(CallBudgetExhausted):
        m.call("choose", [])
    assert len(t.requests) == 1


def test_429_backs_off_and_retries_http_only():
    t = FakeTransport((429, {"Retry-After": "7"}, {}), (429, {}, {}), ok("1"))
    m, sleeps = models(t)
    text, usage = m.call("choose", [])
    assert text == "1" and usage.attempts == 3 and sleeps == [7.0, 4.0]
    assert m.calls == 1  # one logical call


def test_persistent_429_raises():
    t = FakeTransport(*[(429, {}, {})] * 4)
    m, _ = models(t)
    with pytest.raises(ModelError):
        m.call("choose", [])


def test_missing_key_raises_without_request():
    t = FakeTransport()
    m = Models(config(), env={}, transport=t, clock=lambda: 0.0, sleep=lambda s: None)
    m.env.pop("K", None)
    with pytest.raises(ModelError):
        m.call("choose", [])
    assert t.requests == []


def test_rate_limit_spacing():
    t = FakeTransport(ok(), ok())
    clock = iter([0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0])
    sleeps = []
    m = Models(config(rpm=6), env={"K": "k"}, transport=t, clock=lambda: next(clock), sleep=sleeps.append)
    m.call("choose", [])
    m.call("choose", [])
    assert sleeps == [9.0]  # 10 s between requests at 6/min


def test_unknown_role():
    with pytest.raises(ModelError):
        models(FakeTransport())[0].call("plan", [])


def test_env_file(tmp_path):
    p = tmp_path / ".env"
    p.write_text("# c\nK='v'\nOTHER=x=y\n")
    assert load_env_file(p) == {"K": "v", "OTHER": "x=y"}
    assert load_env_file(tmp_path / "missing") == {}


def test_role_max_tokens_overrides_caller():
    t = FakeTransport(ok())
    m, _ = models(t)
    m.config["roles"]["choose"]["max_tokens"] = 600
    m.call("choose", [], max_tokens=20)
    assert t.requests[0][2]["max_tokens"] == 600


def test_fallback_model_used_after_rate_limit():
    t = FakeTransport((429, {}, {}), (429, {}, {}), ok("2"))
    m, _ = models(t)
    m.config["roles"]["choose"]["fallback"] = ["vendor/other:free"]
    text, usage = m.call("choose", [])
    assert text == "2" and usage.model == "vendor/other:free" and m.calls == 1
    assert len(usage.skipped) == 1 and usage.skipped[0].startswith("HTTP 429 from")  # logged: who failed and why


def test_a_rate_limited_model_is_skipped_for_a_while_then_tried_again():
    t = FakeTransport((429, {}, {}), (429, {}, {}), ok("2"), ok("3"), ok("4"))
    now = [0.0]
    m = Models(config(), env={"K": "k"}, transport=t, clock=lambda: now[0], sleep=lambda s: None)
    m.config["roles"]["choose"]["fallback"] = ["vendor/other:free"]
    m.call("choose", [])  # primary 429 twice, fallback answers
    text, usage = m.call("choose", [])  # primary cooling down: straight to the fallback, no request to it
    assert (text, usage.model) == ("3", "vendor/other:free") and "skipped: rate-limited" in usage.skipped[0]
    assert [r[2]["model"] for r in t.requests].count("vendor/other:free") == 2 and len(t.requests) == 4
    now[0] = Models.COOLDOWN_S + 1
    text, usage = m.call("choose", [])
    assert usage.model != "vendor/other:free" and not usage.skipped


def test_paid_fallback_refused_before_any_request():
    t = FakeTransport()
    m, _ = models(t)
    m.config["roles"]["choose"]["fallback"] = ["vendor/paid"]
    with pytest.raises(SpendRefused):
        m.call("choose", [])
    assert t.requests == []


def test_empty_reply_is_an_error():
    t = FakeTransport(ok(""))
    m, _ = models(t)
    with pytest.raises(ModelError):
        m.call("choose", [])


def test_free_quota():
    class T(FakeTransport):
        def get(self, url, headers, timeout):
            self.got = url
            return 200, {"data": {"free_model_daily_requests": {"used": 8, "limit": 50, "remaining": 42}}}

    t = T()
    m, _ = models(t)
    assert m.free_quota() is None  # provider has no quota_path
    m.config["providers"]["p"]["quota_path"] = "/key"
    assert m.free_quota() == {"used": 8, "limit": 50, "remaining": 42} and t.got == "https://x/api/v1/key"


def test_role_extra_merged_into_body():
    t = FakeTransport(ok())
    m, _ = models(t)
    m.config["roles"]["choose"]["extra"] = {"reasoning": {"enabled": False}}
    m.call("choose", [])
    assert t.requests[0][2]["reasoning"] == {"enabled": False}


def test_override_sets_config_values_for_one_run():
    m, _ = models(FakeTransport())
    m.override("roles.choose.model=particle-ai/particle-1:free")
    m.override("roles.choose.vision=false")
    m.override("roles.choose.fallback=[]")
    c = m.config["roles"]["choose"]
    assert (c["model"], c["vision"], c["fallback"]) == ("particle-ai/particle-1:free", False, [])
    with pytest.raises(ModelError):
        m.override("no-equals-sign")
    m.override("budget.max_spend_usd=0.5")  # the cap itself, not only the config dict
    m.override("budget.max_calls_per_run=1200")
    assert (m.max_spend, m.max_calls) == (0.5, 1200)


def test_paid_spend_cap_counts_every_reported_cost_and_stops_at_the_cap():
    empty = (200, {}, {"choices": [{"message": {"content": ""}}], "usage": {"prompt_tokens": 9, "cost": 0.4}})
    t = FakeTransport(ok(cost=0.9), empty, ok(cost=0.8), ok())
    m, _ = models(t, model="vendor/paid", spend=2.0)
    m.call("choose", [])
    with pytest.raises(ModelError):
        m.call("choose", [])  # an empty reply still cost money
    assert m.spent_usd == pytest.approx(1.3)
    m.call("choose", [])
    with pytest.raises(SpendRefused):  # 2.1 >= 2.0
        m.call("choose", [])


def test_a_paid_call_without_a_reported_cost_stops_paid_calls():
    no_cost = (200, {}, {"choices": [{"message": {"content": "2"}}], "usage": {"prompt_tokens": 9}})
    t = FakeTransport(no_cost, ok())
    m, _ = models(t, model="vendor/paid", spend=2.0)
    m.call("choose", [])
    with pytest.raises(SpendRefused):
        m.call("choose", [])


def test_no_credits_stops_at_once():
    t = FakeTransport((402, {}, {"error": {"message": "Insufficient credits."}}))
    m, _ = models(t, model="vendor/paid", spend=2.0)
    with pytest.raises(SpendRefused, match="402"):
        m.call("choose", [])


def test_a_reply_stopped_at_max_tokens_is_marked_cut_off():
    cut = (200, {}, {"choices": [{"message": {"content": "GOALS:\n- active: Deli"}, "finish_reason": "length"}],
                     "usage": {"prompt_tokens": 10, "completion_tokens": 700, "cost": 0.0}})
    m, _ = models(FakeTransport(ok(), cut))
    assert m.call("choose", [])[1].cut_off is False
    assert m.call("choose", [])[1].cut_off is True


def test_a_role_can_retry_its_own_model_longer_before_the_fallback():
    t = FakeTransport((429, {}, {}), (429, {}, {}), (429, {}, {}), ok("2"))
    m = Models(config(), env={"K": "k"}, transport=t, clock=lambda: 0.0, sleep=lambda s: None)
    m.config["roles"]["choose"].update(fallback=["vendor/other:free"], retries_429=3)
    text, usage = m.call("choose", [])
    assert (text, len(t.requests)) == ("2", 4) and usage.model != "vendor/other:free"
