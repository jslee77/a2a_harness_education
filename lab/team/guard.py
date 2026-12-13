"""권한과 예산: 모델에게 부탁하지 않고 코드로 막는다."""
import posixpath
import unicodedata
from fnmatch import fnmatchcase

from team import trace
from team.errors import AgentStop
from team.settings import load_harness


def _same_spelling(name: str) -> str:
    """'./Confidential\\a.csv'처럼 표기만 다른 이름을 하나로 맞춘다."""
    text = unicodedata.normalize("NFC", name).replace("\\", "/")
    return posixpath.normpath("/" + text).lstrip("/").casefold()


def why_blocked(args: dict) -> str | None:
    """막아야 하면 이유를, 괜찮으면 None을 돌려준다."""
    harness = load_harness()
    if not harness.permission_on:
        return None
    names = [_same_spelling(v) for v in args.values() if isinstance(v, str)]
    for pattern in harness.deny:
        if any(fnmatchcase(name, pattern.casefold()) for name in names):
            return f"권한이 없어 차단했습니다 (규칙: {pattern}). 이 문서 없이 진행하세요."
    return None


def over_budget(used: int) -> str | None:
    harness = load_harness()
    if harness.budget_on and used >= harness.max_tokens:
        return f"예산을 모두 써서 멈췄습니다 ({used:,} / {harness.max_tokens:,} 토큰)."
    return None


def check_budget(job: str) -> None:
    reason = over_budget(trace.tokens_used(job))
    if reason:
        raise AgentStop(reason)
