"""슬라이드의 움직이는 그림. 클릭할 때마다 fragment가 하나씩 나타나고, 선은 그려지듯 나타난다."""
W, H = 1728, 640


def _svg(title: str, body: str, height: int = H) -> str:
    return f'<svg class="fig" viewBox="0 0 {W} {height}" role="img" aria-label="{title}">{body}</svg>'


def _box(x: int, y: int, w: int, h: int, name: str, note: str = "", kind: str = "") -> str:
    middle = y + h / 2
    small = " low" if h < 100 else ""
    texts = f'<text class="nm{small}" text-anchor="middle" x="{x + w / 2}" y="{middle + (2 if note else 14 if small else 20)}">{name}</text>'
    texts += f'<text class="nt" text-anchor="middle" x="{x + w / 2}" y="{middle + 50}">{note}</text>' if note else ""
    return f'<g class="box {kind}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/>{texts}</g>'


def _line(d: str, kind: str = "") -> str:
    """끝에 화살촉이 달린 선."""
    return f'<path class="draw {kind}" pathLength="1" d="{d}"/>'


def _head(x: float, y: float, turn: int) -> str:
    return f'<path class="tip" d="M-20 -13 L2 0 L-20 13" transform="translate({x} {y}) rotate({turn})"/>'


def _label(x: float, y: float, text: str, kind: str = "", anchor: str = "middle") -> str:
    return f'<text class="lb {kind}" x="{x}" y="{y}" text-anchor="{anchor}">{text}</text>'


def _stamp(x: float, y: float, text: str, kind: str = "") -> str:
    shape = '<rect x="-74" y="-44" width="148" height="88" rx="6"/>' if kind == "reject" else '<circle r="66"/>'
    return f'<g transform="translate({x} {y})"><g class="seal-mark">{shape}<text y="15" text-anchor="middle">{text}</text></g></g>'


def _step(index: int, body: str) -> str:
    return f'<g class="fragment" data-fragment-index="{index}">{body}</g>'


def loop() -> str:
    """질문 → 생각 → 도구 → 다시 생각 → 답."""
    parts = [
        _box(560, 210, 400, 220, "모델", "생각하고 말한다", "core"),
        _box(1260, 210, 400, 220, "프로그램", "도구를 실행한다"),
        _step(0, _line("M60 320 H548") + _head(552, 320, 0) + _label(300, 290, "응답률이 몇 %야?")),
        _step(1, _label(650, 168, "“설문 파일을 봐야겠어”", "say")),
        _step(2, _line("M880 206 C980 70 1260 70 1400 200") + _head(1402, 203, 48) + _label(1130, 78, "survey.csv 열어 줘")),
        _step(3, _line("M1400 434 C1260 580 980 580 880 440") + _head(877, 436, 230) + _label(1130, 600, "설문 120줄") + _label(1110, 312, "더 볼 것이", "soft") + _label(1110, 354, "없을 때까지", "soft")),
        _step(4, _line("M640 434 V560 H78") + _head(74, 560, 180) + _label(330, 540, "72.5%입니다", "strong")),
    ]
    return _svg("에이전트 반복: 모델이 생각하고, 프로그램이 도구를 실행하고, 결과를 들고 다시 생각한 뒤 답한다", "".join(parts))


def plug() -> str:
    """앱 3 × 시스템 4 = 12개의 연결이 3 + 4 = 7개로."""
    apps, systems = ("챗봇", "코딩 도구", "리서처"), ("설문", "규정", "비용", "회의록")

    def side(left: int, joined: bool) -> str:
        tops = [left + 130 + i * 260 for i in range(3)]
        lows = [left + 80 + i * 207 for i in range(4)]
        if joined:
            wires = "".join(_line(f"M{x} 152 V268") for x in tops) + "".join(_line(f"M{x} 348 V452") for x in lows)
            wires += f'<g class="box hub"><rect x="{left + 10}" y="270" width="760" height="78"/><text class="nm low" text-anchor="middle" x="{left + 390}" y="324">MCP 규격</text></g>'
        else:
            wires = "".join(_line(f"M{a} 152 L{b} 452", "thin") for a in tops for b in lows)
        boxes = "".join(_box(x - 110, 60, 220, 92, n) for x, n in zip(tops, apps, strict=True))
        boxes += "".join(_box(x - 85, 452, 170, 92, n) for x, n in zip(lows, systems, strict=True))
        note = "3 + 4 = 7개" if joined else "3 × 4 = 12개"
        return wires + boxes + _label(left + 390, 622, note, "strong")

    return _svg("따로 연결하면 12개, MCP 규격을 두면 7개", side(20, False) + _step(0, side(930, True)))


def memo() -> str:
    """팀장과 리서처 사이의 협조전 왕복."""
    left, right = 330, 1300
    rows = [100, 210, 325, 440, 555]

    def go(y: int, text: str) -> str:
        return _line(f"M{left} {y} H{right - 6}") + _head(right - 4, y, 0) + _label((left + right) / 2, y - 20, text)

    def back(y: int, text: str) -> str:
        return _line(f"M{right} {y} H{left + 6}", "dash") + _head(left + 4, y, 180) + _label((left + right) / 2, y - 20, text)

    def state(y: int, name: str, word: str) -> str:
        return _label(right + 50, y - 4, name, "code", "start") + _label(right + 50, y + 36, word, "soft", "start")

    lanes = f'<path class="lane" d="M{left} 60 V640 M{right} 60 V640"/>' + _label(left, 40, "팀장", "who") + _label(right, 40, "리서처", "who")
    steps = [
        back(rows[0], "명함: 사내 자료를 조사합니다"),
        go(rows[1], "협조전: 응답률을 조사해 주세요") + state(rows[1], "SUBMITTED", "접수번호 4994bf"),
        back(rows[2], "지금 하고 있습니다") + state(rows[2], "WORKING", "처리 중"),
        back(rows[3], "첨부: 조사 메모") + state(rows[3], "Artifact", "결과물"),
        back(rows[4], "끝났습니다") + state(rows[4], "COMPLETED", "완료"),
    ]
    return _svg("협조전 왕복: 명함 확인, 접수, 처리 중, 결과물, 완료", lanes + "".join(_step(i, s) for i, s in enumerate(steps)), 660)


def revise() -> str:
    """작성 → 반려 → 수정 → 승인 → 사람의 결재."""
    parts = [
        _box(40, 210, 340, 200, "작성자"),
        _box(760, 210, 340, 200, "검수자"),
        _step(0, _line("M384 270 H746") + _head(750, 270, 0) + _label(568, 245, "보고서")),
        _step(1, _stamp(930, 130, "반려", "reject") + _line("M930 414 V540 H210 V426") + _head(210, 420, 270) + _label(570, 520, "“출처를 붙이세요”") + _label(570, 608, "최대 2번", "strong")),
        _step(2, _line("M384 350 H746") + _head(750, 350, 0) + _label(568, 392, "수정본") + _stamp(1160, 210, "승인")),
        _step(3, _box(1350, 210, 340, 200, "사람", "", "human") + _line("M1104 330 H1336") + _head(1340, 330, 0) + _stamp(1520, 500, "결재")),
    ]
    return _svg("반려되면 고쳐서 다시 내고, 승인되면 사람이 결재한다. 수정은 최대 2번", "".join(parts))


FIGURES = {"loop": loop, "plug": plug, "memo": memo, "revise": revise}
