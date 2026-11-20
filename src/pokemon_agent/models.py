"""Model adapters (A11). Code asks for a role; config/models.toml picks the model.

The only module with provider- or model-specific code. Every call returns
(text, Usage). Spend guard (A9): while max_spend_usd is 0, any model whose id does
not end in ':free' is refused before a request is sent.
"""

from __future__ import annotations

import base64
import io
import json
import os
import ssl
import time
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path


class ModelError(RuntimeError):
    pass


class SpendRefused(ModelError):
    pass


class CallBudgetExhausted(ModelError):
    pass


class RateLimited(ModelError):
    pass


@dataclass(frozen=True)
class Usage:
    role: str
    model: str
    latency_s: float
    prompt_tokens: int | None
    completion_tokens: int | None
    cost_usd: float | None
    cost_source: str  # reported | unknown
    attempts: int  # HTTP attempts, including 429 retries
    skipped: tuple[str, ...] = ()  # fallback: earlier models tried for this call and why each failed
    cut_off: bool = False  # the reply stopped at max_tokens (finish_reason "length"): its last part is missing


class UrllibTransport:
    """POST JSON with the standard library. Returns (status, headers, body_dict).

    CA certificates come from certifi: python.org builds of Python on macOS ship
    without a usable trust store (D-013).
    """

    def __init__(self):
        import certifi

        self.context = ssl.create_default_context(cafile=certifi.where())

    def post(self, url: str, headers: dict, body: dict, timeout: float):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=self.context) as resp:
                return resp.status, dict(resp.headers), json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                payload = json.loads(e.read() or b"{}")
            except json.JSONDecodeError:
                payload = {}
            return e.code, dict(e.headers or {}), payload
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            raise ModelError(f"network error: {e}") from None

    def get(self, url: str, headers: dict, timeout: float):
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=self.context) as resp:
                return resp.status, json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, {}
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            raise ModelError(f"network error: {e}") from None


def load_env_file(path: str | Path) -> dict[str, str]:
    """KEY=VALUE lines; missing file -> {}. Values are never logged."""
    p = Path(path)
    if not p.exists():
        return {}
    out = {}
    for line in p.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def image_part(frame) -> dict:
    """An RGBA frame (numpy) as an OpenAI-style image_url content part (PNG data URL)."""
    from PIL import Image

    buf = io.BytesIO()
    Image.fromarray(frame).convert("RGB").save(buf, format="PNG")
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()}}


class Models:
    MAX_429_RETRIES = 3
    TIMEOUT_S = 60.0
    COOLDOWN_S = 8.0  # D-104, D-106: a model still rate-limited after its retry is skipped this long while fallbacks
    # exist; short because a 429 costs no free quota and the last fallback (super-vl) picks worse (RUN011 seg. 2: 63%)

    def __init__(self, config: dict, *, env: dict | None = None, transport=None,
                 clock=time.monotonic, sleep=time.sleep):
        self.config = config
        self.env = dict(os.environ) | (env or {})
        self.transport = transport or UrllibTransport()
        self.clock, self.sleep = clock, sleep
        self._read_budget()
        self.calls = 0
        self.spent_usd = 0.0
        self.cost_unknown = False
        self._last_request = None
        self._cool_until: dict[str, float] = {}  # model -> clock time it may be tried again (D-104)

    @classmethod
    def from_files(cls, config_path="config/models.toml", env_path=".env", **kw) -> Models:
        with open(config_path, "rb") as f:
            config = tomllib.load(f)
        return cls(config, env=load_env_file(env_path), **kw)

    def model_for(self, role: str) -> tuple[dict, str]:
        try:
            r = self.config["roles"][role]
            return self.config["providers"][r["provider"]], r["model"]
        except KeyError as e:
            raise ModelError(f"role {role!r} not configured: {e}") from None

    def check_spend(self, model: str) -> None:
        if self.max_spend <= 0 and not model.endswith(":free"):
            raise SpendRefused(f"{model} is not ':free' and max_spend_usd is 0")
        if self.cost_unknown and not model.endswith(":free"):
            raise SpendRefused("a paid call reported no cost, so the spend cap cannot be kept: no more paid calls")
        if self.max_spend > 0 and self.spent_usd >= self.max_spend:
            raise SpendRefused(f"spend cap reached: {self.spent_usd:.4f} >= {self.max_spend}")

    def free_quota(self, role: str = "choose") -> dict | None:
        """Provider-reported free-model daily quota ({used, limit, remaining}), if the provider has one."""
        provider, _ = self.model_for(role)
        path = provider.get("quota_path")
        if not path:
            return None
        status, payload = self.transport.get(provider["base_url"].rstrip("/") + path, self._headers(provider), 30)
        if status != 200:
            return None
        return (payload.get("data") or {}).get("free_model_daily_requests")

    def reply_limit(self, role: str, default: int = 300) -> int:
        """Tokens a reply of `role` may use before it is cut off (the role's `max_tokens` in config)."""
        return int(self.config["roles"][role].get("max_tokens", default))

    def call(self, role: str, messages: list[dict], *, max_tokens: int = 300,
             temperature: float = 0.2) -> tuple[str, Usage]:
        """One logical model call. Retries only HTTP 429 (with backoff); never game actions.

        A role's `max_tokens` in config overrides the caller's (reasoning models spend
        hundreds of hidden tokens before answering); a role's `extra` table is merged
        into the request body (e.g. provider reasoning switches). If the role lists `fallback`
        models, a model that stays rate-limited, errors or answers empty is skipped
        for the next one (each attempt still passes the spend guard). A role's `retries_429` sets how often its
        own model is retried after a 429 before a fallback (default 1 with fallbacks).
        """
        provider, model = self.model_for(role)
        fallbacks = list(self.config["roles"][role].get("fallback", []))
        retries = int(self.config["roles"][role].get("retries_429", 1 if fallbacks else self.MAX_429_RETRIES))
        max_tokens = self.reply_limit(role, max_tokens)
        for m in [model] + fallbacks:
            self.check_spend(m)
        if self.max_calls and self.calls >= self.max_calls:
            raise CallBudgetExhausted(f"max_calls_per_run={self.max_calls} reached")
        self.calls += 1
        errors = []
        candidates = [model] + fallbacks
        for i, candidate in enumerate(candidates):
            if candidate in self._cool_until and self._cool_until[candidate] > self.clock() and i < len(candidates) - 1:
                errors.append(f"{candidate} skipped: rate-limited less than {self.COOLDOWN_S:.0f} s ago")
                continue
            try:
                text, usage = self._request(role, provider, candidate, messages, max_tokens, temperature,
                                            retries=retries if i == 0 else 1)
                return text, replace(usage, skipped=tuple(e[:160] for e in errors))
            except SpendRefused:
                raise  # no credits or the cap: a fallback model would not help
            except RateLimited as e:
                self._cool_until[candidate] = self.clock() + self.COOLDOWN_S
                errors.append(str(e))
            except ModelError as e:
                errors.append(str(e))
        raise ModelError(" | ".join(errors))

    def _read_budget(self) -> None:
        budget = self.config.get("budget", {})
        self.max_spend = float(budget.get("max_spend_usd", 0))
        self.max_calls = int(budget.get("max_calls_per_run", 0))
        rpm = float(budget.get("requests_per_minute", 0))
        self.min_interval = 60.0 / rpm if rpm > 0 else 0.0

    def override(self, setting: str) -> None:
        """Apply one `dotted.key=value` setting (value as a TOML literal, else a string), e.g. for comparison runs:
        `roles.choose.model=particle-ai/particle-1:free`, `roles.choose.vision=false`, `roles.choose.fallback=[]`."""
        key, sep, raw = setting.partition("=")
        if not sep or not key.strip():
            raise ModelError(f"--set needs key=value, got {setting!r}")
        try:
            value = tomllib.loads(f"v = {raw}")["v"]
        except tomllib.TOMLDecodeError:
            value = raw
        *path, last = key.strip().split(".")
        node = self.config
        for part in path:
            node = node.setdefault(part, {})
        node[last] = value
        self._read_budget()  # budget.max_spend_usd=0.5 must change the cap, not only the config

    def _headers(self, provider: dict) -> dict:
        headers = {"Content-Type": "application/json"}
        key_env = provider.get("api_key_env") or ""
        if key_env:
            key = self.env.get(key_env)
            if not key:
                raise ModelError(f"{key_env} not set (env or .env)")
            headers["Authorization"] = f"Bearer {key}"
        return headers

    def _request(self, role, provider, model, messages, max_tokens, temperature, retries) -> tuple[str, Usage]:
        headers = self._headers(provider)
        body = {"model": model, "messages": messages, "max_tokens": max_tokens,
                "temperature": temperature, "usage": {"include": True}} | self.config["roles"][role].get("extra", {})
        url = provider["base_url"].rstrip("/") + "/chat/completions"

        start = self.clock()
        for attempt in range(1, retries + 2):
            self._pace()
            status, resp_headers, payload = self.transport.post(url, headers, body, self.TIMEOUT_S)
            if status == 429 and attempt <= retries:
                retry_after = resp_headers.get("Retry-After") or resp_headers.get("retry-after")
                self.sleep(float(retry_after) if retry_after else 2.0 ** attempt)
                continue
            break
        if status != 200:
            msg = (payload.get("error") or {}).get("message", "") if isinstance(payload, dict) else ""
            if status == 402:  # no credits on the account: no other model or retry can help, stop the run
                raise SpendRefused(f"HTTP 402 from {model}: {msg[:200]}")
            if status == 429:
                raise RateLimited(f"HTTP 429 from {model}: {msg[:200]}")
            raise ModelError(f"HTTP {status} from {model}: {msg[:200]}")
        u = (payload.get("usage") or {}) if isinstance(payload, dict) else {}
        cost = u.get("cost")
        if isinstance(cost, (int, float)):  # counted before any check below: an empty paid reply still costs
            self.spent_usd += float(cost)
        elif not model.endswith(":free"):
            self.cost_unknown = True  # a paid call without a reported cost: the cap cannot be kept, stop paying
        try:
            text = payload["choices"][0]["message"]["content"] or ""
            cut_off = payload["choices"][0].get("finish_reason") == "length"
        except (KeyError, IndexError, TypeError):
            raise ModelError(f"malformed response from {model}") from None
        if not text.strip():
            raise ModelError(f"empty reply from {model}")

        usage = Usage(role, model, round(self.clock() - start, 3), u.get("prompt_tokens"),
                      u.get("completion_tokens"), float(cost) if isinstance(cost, (int, float)) else None,
                      "reported" if isinstance(cost, (int, float)) else "unknown", attempt, cut_off=cut_off)
        return text, usage

    def _pace(self) -> None:
        if self._last_request is not None and self.min_interval:
            wait = self.min_interval - (self.clock() - self._last_request)
            if wait > 0:
                self.sleep(wait)
        self._last_request = self.clock()
