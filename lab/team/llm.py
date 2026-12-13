"""모델에게 한 번 묻고 한 번 답을 받는다."""
import os
from dataclasses import dataclass
from functools import lru_cache

import anthropic

from team import guard, replay, trace
from team.errors import AgentStop
from team.settings import ROOT

DEFAULT_MODEL = "claude-sonnet-5-5"
EFFORT = "medium"
MAX_ANSWER_TOKENS = 16000
REQUEST_TIMEOUT = 180
RETRIES = 4  # 여럿이 한꺼번에 실행해 잠깐 거절당해도 간격을 두고 다시 묻는다
LIMIT_WORDS = "API usage limits"
NO_KEY_WORDS = "authentication method"  # SDK가 자격 증명을 하나도 찾지 못했을 때
FALLBACK_BETA = "server-side-fallback-2026-07-01"
PROMPTS = ROOT / "prompts"
MODES = ("live", "record", "replay")
USAGE_KEYS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


@dataclass(frozen=True)
class Reply:
    stop_reason: str
    content: list[dict]
    tokens: int
    source: str  # live(실제) | recorded(녹화) | scripted(대본)

    @property
    def text(self) -> str:
        return "\n".join(b["text"] for b in self.content if b["type"] == "text").strip()

    @property
    def tool_calls(self) -> list[dict]:
        return [b for b in self.content if b["type"] == "tool_use"]


def current_mode() -> str:
    mode = os.environ.get("LAB_MODE") or "live"
    if mode not in MODES:
        raise AgentStop(f"LAB_MODE 값은 {', '.join(MODES)} 중 하나여야 합니다 (지금: {mode}).")
    return mode


def current_model() -> str:
    return os.environ.get("MODEL") or DEFAULT_MODEL


@lru_cache(maxsize=1)
def connect() -> anthropic.AsyncAnthropic:
    return anthropic.AsyncAnthropic(timeout=REQUEST_TIMEOUT, max_retries=RETRIES)


async def think(agent: str, messages: list[dict], specs: list[dict], job: str, scene: str = "", schema: dict | None = None) -> Reply:
    """업무 지시서(prompts/이름.md)와 지금까지의 대화를 보내고 답을 받는다."""
    guard.check_budget(job)
    system = (PROMPTS / f"{agent}.md").read_text(encoding="utf-8")
    mode = current_mode()
    if mode == "replay":
        data, source = replay.load(replay.scene_name(agent, scene, system, messages, specs), messages)
    else:
        data, source = await _ask_claude(system, messages, specs, schema), "live"
    if mode == "record":
        replay.save(replay.scene_name(agent, scene, system, messages, specs), messages, data)
    usage = data.get("usage") or {}
    tokens = sum(usage.get(key) or 0 for key in USAGE_KEYS)
    trace.record(job, agent, "think", tokens=tokens, usage=usage, model=data.get("model", ""), source=source)
    return _usable(Reply(data["stop_reason"], data["content"], tokens, source))


def _usable(reply: Reply) -> Reply:
    if reply.stop_reason == "refusal":
        raise AgentStop("모델이 안전 규칙에 따라 답변을 거절했습니다. 요청 문구를 바꿔 보세요.")
    if reply.stop_reason == "max_tokens":
        raise AgentStop("답변이 너무 길어 중간에 끊겼습니다. 더 짧게 요청해 보세요.")
    return reply


def _why_refused(error: anthropic.APIStatusError) -> str:
    if LIMIT_WORDS in str(error):  # 작업공간 한도는 400, 등급 한도는 429로 온다. 기다려도 풀리지 않는다
        return "정해 둔 지출 한도에 닿았습니다. 강사에게 알리고, .env의 LAB_MODE를 replay로 바꿔 이어 가세요."
    if isinstance(error, anthropic.RateLimitError):
        return "요청이 몰려 있습니다. 잠시 뒤에 다시 실행하세요."
    return f"모델 서버가 요청을 처리하지 못했습니다 (코드 {error.status_code})."


async def _ask_claude(system: str, messages: list[dict], specs: list[dict], schema: dict | None) -> dict:
    output = {"effort": EFFORT, **({"format": {"type": "json_schema", "schema": schema}} if schema else {})}
    request = {
        "model": current_model(),
        "max_tokens": MAX_ANSWER_TOKENS,
        "system": system,
        "messages": messages,
        "output_config": output,
        "cache_control": {"type": "ephemeral"},
        "betas": [FALLBACK_BETA],
        "fallbacks": "default",
        **({"tools": specs} if specs else {}),
    }
    try:
        response = await connect().beta.messages.create(**request)
    except anthropic.AuthenticationError:
        raise AgentStop("API 키가 올바르지 않습니다. .env 파일의 키를 확인하세요.") from None
    except anthropic.APIConnectionError:
        raise AgentStop("모델 서버에 연결하지 못했습니다. 인터넷 연결을 확인하세요.") from None
    except anthropic.APIStatusError as error:
        raise AgentStop(_why_refused(error)) from error
    except TypeError as error:
        if NO_KEY_WORDS not in str(error):
            raise
        raise AgentStop("API 키가 없습니다. .env 파일에 키를 넣거나 LAB_MODE=replay 로 바꾸세요.") from error
    return response.to_dict(mode="json")

