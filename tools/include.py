"""원고 속 {{...}}를 실제 파일의 내용으로 바꾼다. 가리키는 것이 없으면 빌드를 멈춘다.

    {{code: lab/steps/answers/team/loop.py#1-3}}   실습 구간만
    {{code: lab/team/guard.py#def why_blocked}}    그 줄에서 시작하는 덩어리
    {{code: lab/prompts/researcher.md}}            파일 전체
    {{shot: 1-3}}  {{shot: 5-4 tail 10}}           실습 화면(전체 / 앞 N줄 head, 뒤 N줄 tail)
"""
import html
import re
from dataclasses import dataclass
from pathlib import Path

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "handbook" / "captures"
LEXERS = {".py": "python", ".toml": "toml", ".json": "json", ".md": "text", ".csv": "text", ".txt": "text"}
TOKEN = re.compile(r"\{\{(code|shot):\s*([^}]+?)\s*\}\}")


class BuildError(Exception):
    """원고가 가리키는 코드나 화면이 실제와 다를 때."""


@dataclass(frozen=True)
class Code:
    path: str
    text: str


def _stitch(text: str, name: str, path: str) -> str:
    found = re.search(rf"(?ms)^[ ]*# ▼ 실습 {re.escape(name)}\n(.*?)^[ ]*# ▲$", text)
    if not found:
        raise BuildError(f"{path}에 '실습 {name}' 구간이 없습니다.")
    return found[1].rstrip("\n")


def _block(text: str, start: str, path: str) -> str:
    """start로 시작하는 줄부터, 들여쓰기가 처음으로 돌아가기 전까지."""
    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.lstrip().startswith(start)), None)
    if first is None:
        raise BuildError(f"{path}에 '{start}'로 시작하는 줄이 없습니다.")
    depth = len(lines[first]) - len(lines[first].lstrip())
    rest = lines[first + 1 :]
    size = next((i for i, line in enumerate(rest) if line.strip() and len(line) - len(line.lstrip()) <= depth), len(rest))
    return "\n".join([lines[first], *rest[:size]]).rstrip()


def read_code(spec: str) -> Code:
    path, _, part = spec.partition("#")
    file = ROOT / path
    if not file.is_file():
        raise BuildError(f"파일이 없습니다: {path}")
    text = file.read_text(encoding="utf-8").rstrip("\n")
    if re.fullmatch(r"\d-\d", part):
        text = _stitch(text, part, path)
    elif part:
        text = _block(text, part, path)
    return Code(path.replace("lab/steps/answers/", "").removeprefix("lab/"), text)


def paint(code: Code) -> str:
    """글자색을 입힌 HTML. 바깥 상자는 부르는 쪽에서 만든다."""
    lexer = get_lexer_by_name(LEXERS.get(Path(code.path).suffix, "text"), stripnl=False, ensurenl=False)
    return highlight(code.text, lexer, HtmlFormatter(nowrap=True)).rstrip("\n")


def read_shot(spec: str) -> tuple[str, bool]:
    """(화면 글, 일부만 보여 주는지)"""
    name, *cut = spec.split()
    file = SHOTS / f"{name}.txt"
    if not file.is_file():
        raise BuildError(f"화면이 없습니다: {name}. tools/walkthrough.py를 먼저 실행하세요.")
    lines = re.sub(r"─{20,}", "─" * 40, file.read_text(encoding="utf-8").rstrip("\n")).splitlines()
    if not cut:
        return "\n".join(lines), False
    how, size = cut[0], int(cut[1])
    if size >= len(lines):
        return "\n".join(lines), False
    return ("\n".join([*lines[:size], "⋮"]) if how == "head" else "\n".join(["⋮", *lines[-size:]])), True


MARKS = (
    (re.compile(r"^(✔.*)$", re.MULTILINE), "good"),
    (re.compile(r"^(✘.*)$", re.MULTILINE), "bad"),
    (re.compile(r"^(\s*검수: 승인.*)$", re.MULTILINE), "good"),
    (re.compile(r"^(\s*검수: 반려.*)$", re.MULTILINE), "bad"),
    (re.compile(r"^(\s*\w+  차단:.*)$", re.MULTILINE), "bad"),
    (re.compile(r"^(멈춤  .*)$", re.MULTILINE), "bad"),
    (re.compile(r"(점수: \d / \d)"), "strong"),
    (re.compile(r"(?m)(?<=^  -    )(실패)|(?<=^통과   )(실패)|(?<=^실패   )(실패)"), "bad"),
    (re.compile(r"(?m)(?<=^  -    )(통과)|(?<=^통과   )(통과)|(?<=^실패   )(통과)"), "good"),
)


def paint_shot(text: str) -> str:
    """통과, 반려, 차단을 실제 화면처럼 색으로 구분한다."""
    shown = html.escape(text, quote=False)
    for pattern, name in MARKS:
        shown = pattern.sub(lambda m, n=name: f'<span class="{n}">{m[0]}</span>', shown)
    return shown


def check_explained(code: Code, fragments: list[str]) -> None:
    """줄별 설명에 적힌 코드 조각이 실제 코드에 있는지 확인한다."""
    missing = [f for f in fragments if f not in code.text]
    if missing:
        raise BuildError(f"{code.path}에 없는 코드를 설명하고 있습니다: {missing}")
