"""유인물 두 장(A4): 용어 한 장 요약, 월요일 적용 워크시트."""
import re
from pathlib import Path

from fonts import font_css, missing_glyphs
from include import ROOT, BuildError

SOURCE = ROOT / "handouts" / "src"
TEMPLATES = ROOT / "tools" / "templates"


def _page(source: Path) -> Path:
    body = source.read_text(encoding="utf-8")
    title = re.search(r"<h1>(.*?)</h1>", body)
    if title is None:
        raise BuildError(f"{source.name}에 제목(h1)이 없습니다.")
    shown = re.sub(r"<[^>]+>", "", body)
    if lost := missing_glyphs("GowunBatang-Bold.ttf", title[1]):
        raise BuildError(f"제목 글꼴에 없는 글자: {lost}")
    style = font_css(shown) + (TEMPLATES / "handouts.css").read_text(encoding="utf-8")
    out = source.parent.parent / source.name
    out.write_text(
        '<!DOCTYPE html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title[1]} · AI 팀에게 일 맡기기</title>\n<style>{style}</style>\n</head>\n<body>\n{body}</body>\n</html>\n",
        encoding="utf-8",
    )
    return out


def build() -> list[Path]:
    return [_page(source) for source in sorted(SOURCE.glob("*.html"))]
