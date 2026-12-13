import json
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from team import llm, replay, trace
from team.errors import AgentStop

pytestmark = pytest.mark.anyio
ASK = [{"role": "user", "content": "질문"}]


def fake_claude(monkeypatch, result):
    sent = {}

    async def create(**request):
        sent.update(request)
        if isinstance(result, Exception):
            raise result
        return result

    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))
    monkeypatch.setenv("LAB_MODE", "live")
    monkeypatch.setattr(llm, "connect", lambda: client)
    return sent


def answer(stop_reason="end_turn", text="답"):
    body = {"stop_reason": stop_reason, "content": [{"type": "text", "text": text}]}
    usage = {"input_tokens": 100, "output_tokens": 20, "cache_creation_input_tokens": 5, "cache_read_input_tokens": 7}
    return SimpleNamespace(to_dict=lambda **_: {**body, "usage": usage, "model": "claude-sonnet-5-5"})


async def test_live_call_uses_the_default_model_and_logs_every_token(monkeypatch):
    monkeypatch.delenv("MODEL", raising=False)
    sent = fake_claude(monkeypatch, answer())
    reply = await llm.think("writer", ASK, [], "job-1")
    assert reply.text == "답" and reply.source == "live"
    assert sent["model"] == "claude-sonnet-5-5" and sent["fallbacks"] == "default"
    assert not {"temperature", "top_p", "top_k"} & set(sent)
    assert trace.tokens_used("job-1") == 132


async def test_model_is_replaceable_from_the_environment(monkeypatch):
    monkeypatch.setenv("MODEL", "claude-haiku-5-5")
    sent = fake_claude(monkeypatch, answer())
    await llm.think("writer", ASK, [], "job-1")
    assert sent["model"] == "claude-haiku-5-5"


@pytest.mark.parametrize("reason,hint", [("refusal", "거절"), ("max_tokens", "길어")])
async def test_unusable_replies_stop_with_a_reason(monkeypatch, reason, hint):
    fake_claude(monkeypatch, answer(stop_reason=reason))
    with pytest.raises(AgentStop, match=hint):
        await llm.think("writer", ASK, [], "job-1")


def status_error(kind, code):
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    return kind("원문 오류", response=httpx2.Response(code, request=request), body=None)


@pytest.mark.parametrize(
    "error,hint",
    [
        (lambda: status_error(anthropic.AuthenticationError, 401), "키"),
        (lambda: status_error(anthropic.RateLimitError, 429), "잠시"),
        (lambda: anthropic.APIConnectionError(request=httpx2.Request("POST", "https://x")), "인터넷"),
        (lambda: status_error(anthropic.InternalServerError, 500), "500"),
    ],
)
async def test_api_errors_become_plain_korean(monkeypatch, error, hint):
    fake_claude(monkeypatch, error())
    with pytest.raises(AgentStop, match=hint) as caught:
        await llm.think("writer", ASK, [], "job-1")
    assert "원문 오류" not in str(caught.value)


LIMIT_REACHED = (
    (anthropic.BadRequestError, 400, "You have reached your specified workspace API usage limits. You will regain access on 2027-01-01."),
    (anthropic.RateLimitError, 429, "You have reached your API usage limits: your organization has crossed its monthly threshold."),
)


@pytest.mark.parametrize("kind,code,message", LIMIT_REACHED)
async def test_a_spend_limit_is_not_mistaken_for_a_busy_server(monkeypatch, kind, code, message):
    """기다려도 풀리지 않으므로 '잠시 뒤에'라고 안내하면 안 된다."""
    response = httpx2.Response(code, request=httpx2.Request("POST", "https://x"))
    fake_claude(monkeypatch, kind(message, response=response, body=None))
    with pytest.raises(AgentStop, match="지출 한도") as caught:
        await llm.think("writer", ASK, [], "job-1")
    assert "잠시" not in str(caught.value)


async def test_replay_past_the_end_explains_itself():
    long_talk = ASK + [{"role": "assistant", "content": []}] * 50
    with pytest.raises(AgentStop, match="녹화"):
        await llm.think("writer", long_talk, [], "job-1")


async def test_record_mode_writes_a_file_replay_can_read(monkeypatch, tmp_path):
    fake_claude(monkeypatch, answer(text="녹화된 답"))
    monkeypatch.setattr(replay, "RECORDINGS", tmp_path)
    monkeypatch.setenv("LAB_MODE", "record")
    await llm.think("writer", ASK, [], "job-1")
    saved = json.loads((tmp_path / "writer.json").read_text(encoding="utf-8"))
    assert saved["source"] == "recorded"
    monkeypatch.setenv("LAB_MODE", "replay")
    reply = await llm.think("writer", ASK, [], "job-2")
    assert reply.text == "녹화된 답" and reply.source == "recorded"


async def test_unknown_mode_is_rejected(monkeypatch):
    monkeypatch.setenv("LAB_MODE", "offline")
    with pytest.raises(AgentStop, match="LAB_MODE"):
        await llm.think("writer", ASK, [], "job-1")


async def test_a_missing_key_is_explained_but_other_type_errors_are_not_hidden(monkeypatch):
    fake_claude(monkeypatch, TypeError("Could not resolve authentication method. Expected one of api_key"))
    with pytest.raises(AgentStop, match="키가 없습니다"):
        await llm.think("writer", ASK, [], "job-1")
    fake_claude(monkeypatch, TypeError("Object of type coroutine is not JSON serializable"))
    with pytest.raises(TypeError, match="coroutine"):
        await llm.think("writer", ASK, [], "job-1")
