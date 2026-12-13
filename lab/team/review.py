"""검수 결과: 승인 여부와 고칠 점. 검수자가 누구든 같은 양식을 쓴다."""
import json
from dataclasses import asdict, dataclass

REVISION_MARK = "[수정본]"  # 다시 쓴 보고서임을 알리는 표시

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "approved": {"type": "boolean", "description": "고칠 점이 없으면 true"},
        "issues": {"type": "array", "items": {"type": "string"}, "description": "고칠 점. 하나에 한 문장"},
    },
    "required": ["approved", "issues"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Review:
    approved: bool
    issues: tuple[str, ...] = ()

    @classmethod
    def parse(cls, text: str) -> "Review":
        """양식에 맞지 않으면 승인으로 넘기지 않고 반려로 본다."""
        try:
            data = json.loads(text)
            approved, issues = data["approved"], data["issues"]
        except (json.JSONDecodeError, KeyError, TypeError):
            return cls(False, ("검수 결과를 읽지 못했습니다.",))
        if type(approved) is not bool or not isinstance(issues, list):
            return cls(False, ("검수 결과의 양식이 맞지 않습니다.",))
        return cls(approved, tuple(str(issue) for issue in issues))

    def to_text(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)
