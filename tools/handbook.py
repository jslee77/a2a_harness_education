"""실습서: handbook/*.md 원고를 index.html 한 파일로 만든다."""
import html
import re
from dataclasses import dataclass, field
from pathlib import Path

from fonts import font_css, missing_glyphs
from include import (
    ROOT,
    TOKEN,
    BuildError,
    Code,
    check_explained,
    paint,
    paint_shot,
    read_code,
    read_shot,
)
from markdown_it import MarkdownIt

SOURCE = ROOT / "handbook"
TEMPLATES = ROOT / "tools" / "templates"
PAGES = ("0-start.md", "1.md", "2.md", "3.md", "4.md", "5.md", "6-next.md")
BOX = re.compile(r"(?ms)^:::(\w+)(?: ([^\n]*))?\n(.*?)^:::$")
META = re.compile(r"(?m)^@(\w+) (.*)\n")
COPY = '<button class="copy" type="button">복사</button>'
NOTES = {"tip": "알아 두기", "warn": "주의", "measure": "직접 재 보니", "mywork": "내 업무로 바꾸면"}


@dataclass
class Page:
    """장 하나를 만드는 동안 기억할 것: 마지막에 나온 코드(줄별 설명 확인용)와 HTML 조각들."""

    md: MarkdownIt
    code: Code | None = None
    parts: list[str] = field(default_factory=list)

    def keep(self, markup: str) -> str:
        self.parts.append(markup)
        return f"\n\nHTMLPART{len(self.parts) - 1}END\n\n"

    def restore(self, text: str) -> str:
        return re.sub(r"<p>HTMLPART(\d+)END</p>", lambda m: self.parts[int(m[1])], text)


def _code_box(page: Page, spec: str) -> str:
    page.code = read_code(spec)
    return f'<figure class="code"><figcaption>{page.code.path}{COPY}</figcaption><pre><code>{paint(page.code)}</code></pre></figure>'


def _shot_box(spec: str) -> str:
    """{{shot: 이름 head 9 | 제목}}  제목을 적으면 성공 화면이 아니라 살펴볼 화면이다."""
    spec, _, title = (part.strip() for part in spec.partition("|"))
    shown, cut = read_shot(spec)
    box = f'<figure class="shot{" look" if title else ""}"><figcaption>{title or "이렇게 보이면 성공"}</figcaption><pre>{paint_shot(shown)}</pre>'
    if cut:
        whole = read_shot(spec.split()[0])[0]
        box += f"<details><summary>화면 전체 보기</summary><pre>{paint_shot(whole)}</pre></details>"
    return box + "</figure>"


def _lines(page: Page, body: str) -> str:
    rows = [re.fullmatch(r"`(.+)` \| (.+)", line) for line in body.strip().splitlines()]
    if not all(rows) or page.code is None:
        raise BuildError(f"줄별 설명의 형식이 잘못됐습니다:\n{body}")
    check_explained(page.code, [row[1] for row in rows])
    items = "".join(f"<div><dt><code>{html.escape(r[1])}</code></dt><dd>{page.md.renderInline(r[2])}</dd></div>" for r in rows)
    guide = '<p class="reading-guide"><b>한 줄씩 읽기</b><span>Claude Code가 쓴 코드는 모양이 조금 다를 수 있습니다. 하는 일이 같으면 됩니다.</span></p>'
    return f'{guide}<dl class="lines">{items}</dl>'


def _stuck(page: Page, body: str) -> str:
    rows = [line.removeprefix("- ").split(" | ") for line in body.strip().splitlines()]
    if any(len(row) != 3 for row in rows):
        raise BuildError(f"막혔을 때 표는 증상 | 원인 | 해결 세 칸이어야 합니다:\n{body}")
    say = page.md.renderInline
    items = "".join(f"<li><b>{say(a)}</b>{'' if b == '-' else f'<span>{say(b)}</span>'}<span class=\"fix\">{say(c)}</span></li>" for a, b, c in rows)
    return f'<details class="stuck"><summary>막혔을 때</summary><ul>{items}</ul></details>'


def _box(page: Page, kind: str, title: str, body: str) -> str:
    text = html.escape(body.rstrip("\n"), quote=False)
    if kind == "claude":
        return f'<div class="road claude"><p class="how">Claude Code에 붙여 넣기{COPY}</p><pre class="ask">{text}</pre></div>'
    if kind == "paste":
        inner = TOKEN.sub(lambda m: _code_box(page, m[2]), body.strip())
        return f'<div class="road paste"><p class="how">{title}</p>{inner}</div>'
    if kind == "run":
        return f'<div class="run"><p class="where">{title or "터미널에"}{COPY}</p><pre>{text}</pre></div>'
    if kind == "screen":
        return f'<pre class="screen">{text}</pre>'
    if kind == "lines":
        return _lines(page, body)
    if kind == "stuck":
        return _stuck(page, body)
    if kind == "answer":
        return f'<details class="answer"><summary>{title}</summary>{page.md.render(body)}</details>'
    if kind in NOTES:
        head = f"<b>{title or NOTES[kind]}</b>"
        return f'<aside class="{kind}">{head}{page.md.render(body)}</aside>'
    raise BuildError(f"모르는 상자입니다: :::{kind}")


def _body(page: Page, text: str) -> str:
    text = BOX.sub(lambda m: page.keep(_box(page, m[1], m[2] or "", m[3])), text)
    text = TOKEN.sub(lambda m: page.keep(_shot_box(m[2]) if m[1] == "shot" else _code_box(page, m[2])), text)
    return page.restore(page.md.render(text)).replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")


def _meta(text: str) -> tuple[dict[str, str], str]:
    return dict(META.findall(text)), META.sub("", text)


def _section(page: Page, chapter: str, order: int, title: str, text: str) -> tuple[str, str]:
    """(본문 HTML, 차례 HTML)"""
    found = re.match(r"(\d-\d)\. (.+)", title)
    number, name = (found[1], found[2]) if found else ("", title)
    key = f"s{number}" if number else f"{chapter}-{order}"
    meta, text = _meta(text)
    facts = [("고칠 파일", f"<code>{meta['file']}</code>")] if "file" in meta else []
    facts += [("걸리는 시간", f"{meta['minutes']}분")] if "minutes" in meta else []
    facts += [("통과 기준", page.md.renderInline(meta["done"]))] if "done" in meta else []
    card = f"<dl class='facts'>{''.join(f'<div><dt>{a}</dt><dd>{b}</dd></div>' for a, b in facts)}</dl>" if facts else ""
    stampable = "done" in meta
    stamp = f'<button class="seal" type="button" data-key="{key}" aria-pressed="false"><span>통과</span></button>' if stampable else ""
    head = f'<header><h2>{f"<i>{number}</i>" if number else ""}{name}</h2>{stamp}{card}</header>'
    link = f'<li><a href="#{key}" {"data-key=" + key if stampable else ""}>{f"<i>{number}</i>" if number else ""}{name}</a></li>'
    return f'<section class="stitch" id="{key}">{head}{_body(page, text)}</section>', link


def _chapter(md: MarkdownIt, name: str) -> tuple[str, str, str]:
    page, text = Page(md), (SOURCE / name).read_text(encoding="utf-8")
    chapter = f"c{name[0]}"
    title, rest = re.match(r"# ([^\n]+)\n(.*)", text, re.DOTALL).groups()
    meta, rest = _meta_top(rest)
    pieces = re.split(r"(?m)^## (.+)\n", rest)[1:]
    made = [_section(page, chapter, i // 2 + 1, pieces[i], pieces[i + 1]) for i in range(0, len(pieces), 2)]
    main = f'<article class="chapter" id="{chapter}"><header class="cover"><h1>{title}</h1><p>{meta["lead"]}</p></header>{"".join(m for m, _ in made)}</article>'
    nav = f'<li><a class="top" href="#{chapter}">{title}</a><ol>{"".join(n for _, n in made)}</ol></li>'
    return main, nav, title


def _meta_top(text: str) -> tuple[dict[str, str], str]:
    head, mark, rest = text.partition("\n## ")
    meta, _ = _meta(head + "\n")
    return meta, mark + rest


def build() -> Path:
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    made = [_chapter(md, name) for name in PAGES]
    grid = "".join(f'<li data-chapter="c{n}"><span>실습 {n}</span><div><b>대기</b></div></li>' for n in range(1, 6))
    content = "".join(m for m, _, _ in made)
    page = (TEMPLATES / "handbook.html").read_text(encoding="utf-8")
    style = (TEMPLATES / "handbook.css").read_text(encoding="utf-8")
    script = (TEMPLATES / "handbook.js").read_text(encoding="utf-8")
    shown = re.sub(r"<[^>]+>", "", page + content) + "통과대기"
    if lost := missing_glyphs("GowunBatang-Bold.ttf", "".join(re.findall(r"<h[12][^>]*>(.*?)</h[12]>", page + content))):
        raise BuildError(f"제목 글꼴에 없는 글자: {lost}")
    for mark, value in {"STYLE": font_css(shown) + style, "SCRIPT": script, "NAV": "".join(n for _, n, _ in made), "GRID": grid, "MAIN": content}.items():
        page = page.replace(f"<!--{mark}-->", value)
    out = SOURCE / "index.html"
    out.write_text(page, encoding="utf-8")
    return out
