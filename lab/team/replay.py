"""녹화와 재생: 키나 인터넷이 없을 때 저장해 둔 모델 응답으로 실습을 이어 간다."""
import json
import os
from pathlib import Path

from team.errors import AgentStop
from team.settings import ROOT

RECORDINGS = Path(os.environ.get("LAB_RECORDINGS") or ROOT / "recordings")
TOPICS = {"보고서": "report", "급여": "salary", "응답률": "survey"}
KEPT = ("model", "stop_reason", "content", "usage")


def scene_name(agent: str, scene: str, system: str, messages: list[dict], specs: list[dict]) -> str:
    """지금이 실습의 어느 장면인지 이름을 붙인다. 리서처는 질문과 도구에 따라 장면이 다르다."""
    if agent != "researcher":
        return scene or agent
    question = messages[0]["content"]
    topic = next((name for word, name in TOPICS.items() if word in question), None)
    if topic is None:
        raise AgentStop("녹화 모드에서는 실습서에 있는 질문에만 답할 수 있습니다. 다른 질문은 LAB_MODE=live 로 해 보세요.")
    tools = {spec["name"] for spec in specs}
    if "survey_summary" in tools:
        stage = "mcp"
    elif tools:
        stage = "local"
    else:
        stage = "guided" if "출처" in system else "plain"
    return f"{agent}-{topic}-{stage}"


def _turn(messages: list[dict]) -> int:
    return sum(m["role"] == "assistant" for m in messages)


def _was_blocked(messages: list[dict]) -> bool:
    results = [b for m in messages if m["role"] == "user" and isinstance(m["content"], list) for b in m["content"]]
    return any(b.get("is_error") for b in results)


def _read(path: Path) -> dict | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def load(name: str, messages: list[dict]) -> tuple[dict, str]:
    """(모델 응답, 출처)를 돌려준다. 출처는 recorded(녹화) 또는 scripted(대본)."""
    blocked = _read(RECORDINGS / f"{name}-blocked.json") if _was_blocked(messages) else None
    saved = blocked or _read(RECORDINGS / f"{name}.json")
    if saved is None:
        raise AgentStop(f"이 장면은 녹화되어 있지 않습니다 ({name}). LAB_MODE=live 로 실행하세요.")
    question = saved.get("question")
    if question and question != messages[0]["content"]:
        raise AgentStop(f"녹화된 질문과 다릅니다. 녹화 모드에서는 이렇게 물어보세요: {question}")
    turn = _turn(messages)
    if turn >= len(saved["replies"]):
        raise AgentStop("녹화된 응답이 여기서 끝납니다. 이 장면은 LAB_MODE=live 로 실행해야 볼 수 있습니다.")
    return saved["replies"][turn], saved["source"]


def save(name: str, messages: list[dict], data: dict) -> None:
    """차단된 결말은 따로 저장한다. 둘 다 녹화할 때는 차단된 쪽을 먼저 녹화한다."""
    turn = _turn(messages)
    base = RECORDINGS / f"{name}.json"
    path = RECORDINGS / f"{name}-blocked.json" if _was_blocked(messages) else base
    earlier = next((s["replies"][:turn] for p in (path, base) if turn and (s := _read(p)) and len(s["replies"]) >= turn), [])
    question = {"question": messages[0]["content"]} if name.startswith("researcher") else {}
    saved = {"source": "recorded", **question, "replies": [*earlier, {key: data.get(key) for key in KEPT}]}
    path.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
