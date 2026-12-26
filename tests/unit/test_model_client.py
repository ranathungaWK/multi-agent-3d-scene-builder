"""API failures, spending limits, allowed models and secrets (S9 to S11)."""

import json

import httpx
import pytest

from scene_builder.model_client.allowed_models import ModelNotAllowed, require_allowed
from scene_builder.model_client.client_interface import FatalModelError, ModelError, ModelRequest
from scene_builder.model_client.openrouter import OpenRouterClient
from scene_builder.model_client.secret_filter import clean_all
from scene_builder.model_client.spending import LimitReached, Spending

MODEL = "qwen/qwen4-35b-a3b"
KEY = "sk-or-v1-" + "f" * 40
ASK = ModelRequest(agent="planner", model=MODEL, system="s", text="t", reason="test")


def good(text="hello", model=MODEL, cost=0.001):
    usage = {"prompt_tokens": 100, "completion_tokens": 20, "cost": cost}
    return httpx.Response(200, json={"model": model, "choices": [{"message": {"content": text}}], "usage": usage})


def client(monkeypatch, answers, limit=1.0, **more):
    monkeypatch.setenv("OPENROUTER_API_KEY", KEY)
    seen, trace, waits = [], [], []

    def handle(request):
        seen.append(request)
        answer = answers[min(len(seen), len(answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    made = OpenRouterClient(
        Spending(limit, 100_000), trace.append, httpx.MockTransport(handle), waits.append, **more
    )  # fmt: skip
    return made, seen, trace, waits


def test_answer_cost_and_trace(monkeypatch):
    c, seen, trace, _ = client(monkeypatch, [good()])
    assert c.ask(ASK).text == "hello"
    assert c.spending.spent_usd == 0.001 and c.spending.tokens == 120
    assert trace[0]["reason"] == "test" and trace[0]["cost_usd"] == 0.001
    body = json.loads(seen[0].content)
    assert body["provider"]["zdr"] is True and body["provider"]["data_collection"] == "deny"


@pytest.mark.parametrize("bad", [httpx.Response(429), httpx.Response(503), httpx.ReadTimeout("slow"),
                                 httpx.Response(200, text="not json"), good(text="")])  # fmt: skip
def test_temporary_failures_are_retried(monkeypatch, bad):
    c, seen, trace, waits = client(monkeypatch, [bad, bad, good()])
    assert c.ask(ASK).text == "hello"
    assert len(seen) == 3 and len(waits) == 2 and len(trace) == 3


def test_retry_after_is_respected(monkeypatch):
    c, _, _, waits = client(monkeypatch, [httpx.Response(429, headers={"Retry-After": "7"}), good()])
    c.ask(ASK)
    assert waits == [7]


def test_gives_up_after_five_attempts(monkeypatch):
    c, seen, _, _ = client(monkeypatch, [httpx.Response(500)])
    with pytest.raises(ModelError, match="after 5 attempts"):
        c.ask(ASK)
    assert len(seen) == 5


@pytest.mark.parametrize("status,words", [(401, "refused"), (402, "no credit"), (403, "forbidden")])
def test_fatal_errors_stop_at_once(monkeypatch, status, words):
    c, seen, _, _ = client(monkeypatch, [httpx.Response(status)])
    with pytest.raises(FatalModelError, match=words):
        c.ask(ASK)
    assert len(seen) == 1


def test_injected_api_fault_fails_twice_then_works(monkeypatch):
    c, seen, trace, _ = client(monkeypatch, [good()], fail_first=2)
    assert c.ask(ASK).text == "hello"
    assert [t["result"][:8] for t in trace] == ["HTTP 429", "HTTP 429", "ok"] and len(seen) == 1


def test_cost_limit_is_checked_before_sending(monkeypatch):
    c, seen, _, _ = client(monkeypatch, [good()], limit=0.0001)
    with pytest.raises(LimitReached, match="cost limit"):
        c.ask(ASK)
    assert not seen


def test_token_limit():
    with pytest.raises(LimitReached, match="token limit"):
        Spending(1, 100, tokens=100).reserve(0)


@pytest.mark.parametrize("model", ["qwen/qwen4-max", "qwen/qwen3.8-flash", "openai/gpt-5", "qwen/qwen4-35b-a3b:batch"])
def test_other_models_are_refused(monkeypatch, model):
    with pytest.raises(ModelNotAllowed):
        require_allowed(model)
    c, seen, _, _ = client(monkeypatch, [good()])
    with pytest.raises(ModelNotAllowed):
        c.ask(ModelRequest(agent="a", model=model, system="", text=""))
    assert not seen


def test_a_swapped_model_is_noticed(monkeypatch):
    c, _, _, _ = client(monkeypatch, [good(model="qwen/qwen4-max")])
    with pytest.raises(FatalModelError, match="qwen4-max answered"):
        c.ask(ASK)
    c, _, _, _ = client(monkeypatch, [good(model=MODEL + "-20261201")])
    assert c.ask(ASK).text == "hello"


def test_missing_key_is_explained():
    with pytest.raises(FatalModelError, match="OPENROUTER_API_KEY is not set"):
        OpenRouterClient(Spending(1, 1), lambda _: None)


def test_keys_are_removed_everywhere(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "unusual-key-format-123")
    dirty = {"a": [f"x {KEY} y", "Bearer abcdefghijkl"], "b": "unusual-key-format-123"}
    text = str(clean_all(dirty))
    assert KEY not in text and "abcdefgh" not in text and "unusual" not in text


def test_error_messages_never_contain_the_key(monkeypatch):
    c, _, trace, _ = client(monkeypatch, [httpx.Response(400, text=f"bad key {KEY}")])
    with pytest.raises(FatalModelError) as error:
        c.ask(ASK)
    assert KEY not in str(error.value) and KEY not in str(trace)


def test_an_empty_answer_still_shows_its_cost(monkeypatch):
    c, _, trace, _ = client(monkeypatch, [good(text="", cost=0.002), good()])
    c.ask(ASK)
    assert [t["cost_usd"] for t in trace] == [0.002, 0.001] and c.spending.spent_usd == pytest.approx(0.003)
