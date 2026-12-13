"""실습 단계 조립: 완성 코드(steps/answers)에서 아직 안 배운 부분만 빈칸(steps/blanks)으로 바꾼다."""
import re
import shutil
from datetime import datetime
from pathlib import Path

from team.errors import AgentStop
from team.settings import ROOT, output_dir

ANSWERS = ROOT / "steps" / "answers"
BLANKS = ROOT / "steps" / "blanks"
DONE = 6  # 5단계까지 모두 채운 상태
STITCHES = {
    "1-2": "prompts/researcher.md",
    "1-3": "team/loop.py",
    "2-2": "team/docs_server.py",
    "2-3": "team/researcher.py",
    "3-1": "team/cards.py",
    "3-2": "team/executor.py",
    "4-2": "team/lead.py",
    "5-2": "team/lead.py",
    "5-3": "harness.toml",
}
WHOLE_FILE = ("1-2", "5-3")  # 일부가 아니라 파일 전체가 실습인 것
RESET_ONLY = ("team.toml",)  # 빈칸은 없지만 처음 상태로 돌려놓을 파일


def _region(stitch: str) -> re.Pattern:
    return re.compile(rf"(?ms)^([ ]*# ▼ 실습 {stitch}\n)(.*?)(^[ ]*# ▲$)")


def answer_of(stitch: str) -> str:
    text = (ANSWERS / STITCHES[stitch]).read_text(encoding="utf-8")
    if stitch in WHOLE_FILE:
        return text
    found = _region(stitch).search(text)
    if found is None:
        raise AgentStop(f"{STITCHES[stitch]}에 실습 {stitch} 표시가 없습니다.")
    return found.group(2)


def _blank_of(stitch: str) -> str:
    return next(BLANKS.glob(f"{stitch}.*")).read_text(encoding="utf-8")


def compose(path: str, lab: int) -> str:
    """path 파일의 lab단계 시작 모습."""
    text = (ANSWERS / path).read_text(encoding="utf-8")
    for stitch in (s for s, p in STITCHES.items() if p == path and int(s[0]) >= lab):
        blank = _blank_of(stitch)
        text = blank if stitch in WHOLE_FILE else _region(stitch).sub(lambda m, b=blank: m[1] + b + m[3], text)
    return text


def start_files(lab: int) -> dict[str, str]:
    """lab단계를 시작할 때의 파일들: 경로 → 내용."""
    return {path: compose(path, lab) for path in (*dict.fromkeys(STITCHES.values()), *RESET_ONLY)}


def goto(lab: int) -> Path:
    """지금 파일을 복사해 두고 lab단계의 시작 상태로 바꾼다. 복사해 둔 폴더를 돌려준다."""
    backup = output_dir() / "backup" / datetime.now().strftime("%m%d-%H%M%S-%f")
    for path, text in start_files(lab).items():
        current = ROOT / path
        if current.exists():
            (backup / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(current, backup / path)
        current.write_text(text, encoding="utf-8")
    return backup
