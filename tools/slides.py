"""발표 자료: slides/src/*.html 원고를 index.html 한 파일로 만든다. 시간 합계도 확인한다."""
import base64
import html
import re
from pathlib import Path

from figures import FIGURES
from fonts import font_css, missing_glyphs
from include import ROOT, SHOTS, BuildError, paint, paint_shot, read_code, read_shot

SOURCE = ROOT / "slides"
TEMPLATES = ROOT / "tools" / "templates"
REVEAL = ROOT / "tools" / "vendor" / "reveal"
PARTS = ("", "에이전트", "MCP", "A2A", "하네스")
NAMES = ("여는 말", "1부 에이전트", "2부 MCP", "3부 A2A", "4부 하네스", "맺는 말")
TOTAL = 150
SLIDE = re.compile(r"(?s)<slide ([^>]*)>\n(.*?)\s*<notes>\n?(.*?)</notes>\s*</slide>")
ATTR = re.compile(r'(\w+)="([^"]*)"')
TOKEN = re.compile(r"\{\{(code|shot|fig|img|text):\s*([^}]+?)\s*\}\}")


def _excerpt(spec: str) -> str:
    """파일에서 표시한 글이 들어 있는 줄 하나."""
    path, _, mark = spec.partition("#")
    line = next((line for line in (ROOT / path).read_text(encoding="utf-8").splitlines() if mark in line), None)
    if line is None:
        raise BuildError(f"{path}에 '{mark}'가 없습니다.")
    return html.escape(line.replace("**", "").strip(), quote=False)


def _dedent(text: str) -> str:
    lines = text.splitlines()
    depth = min(len(line) - len(line.lstrip()) for line in lines if line.strip())
    return "\n".join(line[depth:] for line in lines)


def _fill(match: re.Match) -> str:
    kind, spec = match[1], match[2]
    if kind == "fig":
        if spec not in FIGURES:
            raise BuildError(f"없는 그림입니다: {spec}")
        return FIGURES[spec]()
    if kind == "img":
        return f"data:image/jpeg;base64,{base64.b64encode((SHOTS / spec).read_bytes()).decode()}"
    if kind == "text":
        return _excerpt(spec)
    if kind == "shot":
        spec, _, title = (part.strip() for part in spec.partition("|"))
        return f'<div class="term"><p>{title or "이렇게 보이면 성공"}</p><pre>{paint_shot(read_shot(spec)[0])}</pre></div>'
    code = read_code(spec)
    painted = paint(type(code)(code.path, _dedent(code.text)))
    return f'<figure class="code"><figcaption>{code.path}</figcaption><pre><code>{painted}</code></pre></figure>'


def _grid(part: int, stamped: bool) -> str:
    def box(number: int) -> str:
        done = number < part or (stamped and number == part)
        fresh = " fresh" if stamped and number == part else ""
        word = "완료" if done else "진행" if number == part else ""
        return f'<li class="{"done" if done else ""}{fresh}"><span>{PARTS[number]}</span><div><b>{word}</b></div></li>'

    return f'<ol class="grid" aria-label="진행 상황">{"".join(map(box, range(1, 5)))}</ol>'


def _timer(minutes: str) -> str:
    return f'<button class="timer" type="button" data-minutes="{minutes}" aria-label="{minutes}분 타이머 시작 또는 멈춤"><b>{int(float(minutes))}:00</b><span>누르면 시작</span></button>'


def _minutes_in_handbook() -> dict[str, int]:
    found: dict[str, int] = {}
    for page in sorted((ROOT / "handbook").glob("[1-5].md")):
        for number, body in re.findall(r"(?m)^## (\d-\d)\. [^\n]+\n((?:@[^\n]+\n)+)", page.read_text(encoding="utf-8")):
            found[number] = int(re.search(r"@minutes (\d+)", body)[1])
    return found


def _check_time(slides: list[dict]) -> None:
    """발표 시간 합계가 150분이고, 실습 시간이 실습서와 같은지 확인한다."""
    handbook, seen = _minutes_in_handbook(), []
    for slide in slides:
        labs = [name for name in slide.get("lab", "").split() if "-" in name]
        seen += labs
        if labs and sum(handbook[name] for name in labs) != float(slide["min"]):
            raise BuildError(f"'{slide['title']}'은 {slide['min']}분인데 실습서의 {labs} 합계는 {sum(handbook[n] for n in labs)}분입니다.")
    if sorted(seen) != sorted(handbook):
        raise BuildError(f"슬라이드와 실습서의 실습이 다릅니다: {set(seen) ^ set(handbook)}")
    total = sum(float(slide["min"]) for slide in slides)
    if total != TOTAL:
        raise BuildError(f"시간 합계가 {total:g}분입니다. {TOTAL}분이어야 합니다.")


def _clock(minutes: float) -> str:
    return f"{int(minutes) // 60}:{int(minutes) % 60:02d}"


def _render(slide: dict, number: int, start: float) -> str:
    part, kind = int(slide["part"]), slide["kind"]
    body = TOKEN.sub(_fill, slide["body"])
    stamped = kind == "stamp"
    last = kind == "title" and part == 5
    title = f"<h2>{slide['title']}</h2>" if "title" in slide else ""
    if kind == "cover":
        body = f'<p class="num">{part}부</p>{body}'
    if stamped:
        body += f'<div class="bigseal"><b>{PARTS[part]}</b><span>완료</span></div>'
    timer = _timer(slide.get("timer") or slide["min"]) if kind in ("lab", "break") else ""
    labs = f'<p class="labs">실습 {" · ".join(slide["lab"].split())}</p>' if "-" in slide.get("lab", "") else ""
    head = f'<header><div><p>{NAMES[part]}</p>{labs}</div>{_grid(part, stamped or last)}</header>'
    cue = f"[{_clock(start)} 시작 · {float(slide['min']):g}분 · {number}번째 장]\n"
    notes = html.escape(cue + "\n".join(line.strip() for line in slide["notes"].strip().splitlines()), quote=False).replace("\n", "<br>")
    return (
        f'<section class="{kind}" data-kind="{kind}"><div class="frame">{head}<div class="body">{title}{body}</div>'
        f'<footer>{timer}<span>{number}</span></footer></div><aside class="notes">{notes}</aside></section>'
    )


def read_slides() -> list[dict]:
    slides = []
    for file in sorted((SOURCE / "src").glob("*.html")):
        text = file.read_text(encoding="utf-8")
        found = SLIDE.findall(text)
        if len(found) != text.count("<slide "):
            raise BuildError(f"{file.name}: 형식이 잘못된 장이 있습니다({text.count('<slide ')}장 중 {len(found)}장만 읽힘).")
        slides += [{**dict(ATTR.findall(attrs)), "body": body, "notes": notes} for attrs, body, notes in found]
    return slides


def _timeline(slides: list[dict], starts: list[float]) -> Path:
    """강사용 시간표: 장 번호와 시작 시각을 원고에서 그대로 뽑는다."""
    rows = [
        f"| {_clock(start)} | {number} | {float(s['min']):g} | {NAMES[int(s['part'])]} | {_name_of(s)} |"
        for number, (s, start) in enumerate(zip(slides, starts, strict=True), 1)
    ]
    out = ROOT / "instructor" / "timeline.md"
    head = "# 장별 시간표\n\n슬라이드를 빌드할 때 저절로 만들어집니다. 직접 고치지 마세요.\n\n| 시작 | 장 | 분 | 구간 | 제목 |\n|---|---|---|---|---|\n"
    out.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
    return out


def _name_of(slide: dict) -> str:
    if "title" in slide:
        labs = f" ({', '.join(slide['lab'].split())})" if "-" in slide.get("lab", "") else ""
        return slide["title"] + labs
    if slide["kind"] == "stamp":
        return f"{PARTS[int(slide['part'])]} 결재 도장"
    return re.sub(r"<[^>]+>", " ", re.search(r"<h[12]>(.*?)</h[12]>", slide["body"])[1]).strip()


def build() -> list[Path]:
    slides = read_slides()
    _check_time(slides)
    starts = [sum(float(s["min"]) for s in slides[:i]) for i in range(len(slides))]
    content = "\n".join(_render(s, i + 1, starts[i]) for i, s in enumerate(slides))
    shown = re.sub(r"<[^>]+>|data:image[^\"]+", "", content)
    if lost := missing_glyphs("GowunBatang-Bold.ttf", "".join(re.findall(r"<h[12]>(.*?)</h[12]>", content))):
        raise BuildError(f"제목 글꼴에 없는 글자: {lost}")
    page = (TEMPLATES / "slides.html").read_text(encoding="utf-8")
    style = "\n".join((REVEAL / name).read_text(encoding="utf-8") for name in ("reset.css", "reveal.css"))
    style += font_css(shown) + (TEMPLATES / "slides.css").read_text(encoding="utf-8")
    parts = {
        "STYLE": style,
        "SLIDES": content,
        "REVEAL": (REVEAL / "reveal.js").read_text(encoding="utf-8").replace("</script", "<\\/script"),
        "NOTES": (REVEAL / "notes.js").read_text(encoding="utf-8").replace("</script", "<\\/script"),
        "SCRIPT": (TEMPLATES / "slides.js").read_text(encoding="utf-8"),
    }
    for mark, value in parts.items():
        page = page.replace(f"<!--{mark}-->", value)
    out = SOURCE / "index.html"
    out.write_text(page, encoding="utf-8")
    print(f"  {len(slides)}장, {TOTAL}분")
    return [out, _timeline(slides, starts)]
