"""업무일지: 누가 언제 무엇을 했는지 한 줄씩 남긴다."""
import json
from datetime import datetime

from team.settings import output_dir

MAX_TEXT = 4000


def _path():
    return output_dir() / "trace.jsonl"


def record(job: str, agent: str, kind: str, **detail) -> None:
    short = {k: v[:MAX_TEXT] if isinstance(v, str) else v for k, v in detail.items()}
    event = {"time": datetime.now().isoformat(timespec="milliseconds"), "job": job, "agent": agent, "kind": kind, **short}
    _path().parent.mkdir(parents=True, exist_ok=True)
    with _path().open("a", encoding="utf-8") as file:
        file.write(json.dumps(event, ensure_ascii=False) + "\n")


def read(job: str | None = None) -> list[dict]:
    if not _path().exists():
        return []
    lines = _path().read_text(encoding="utf-8").split("\n")  # splitlines()는 답변 속 특수한 줄바꿈에서도 잘라 버린다
    events = [event for line in lines if (event := _parse(line))]
    return [e for e in events if job is None or e["job"] == job]


def _parse(line: str) -> dict | None:
    try:
        return json.loads(line)
    except json.JSONDecodeError:  # 빈 줄이거나, 다른 팀원이 아직 쓰는 중인 마지막 줄
        return None


def tokens_used(job: str) -> int:
    return sum(e.get("tokens", 0) for e in read(job) if e["kind"] == "think")
