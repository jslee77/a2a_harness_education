"""쓰는 글자만 남긴 글꼴을 CSS에 심는다. 파일 하나만 있으면 인터넷 없이도 같은 모양으로 보인다."""
import base64
import io
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

FONTS = Path(__file__).resolve().parent / "fonts"
ALWAYS = "".join(map(chr, range(32, 127))) + "·…→←✔✘─│▼▲⋮“”‘’×≥"


def _subset(name: str, text: str) -> bytes:
    font = TTFont(FONTS / name)
    options = subset.Options(flavor="woff2", layout_features=["*"], notdef_outline=True, name_IDs=["*"])
    worker = subset.Subsetter(options)
    worker.populate(text="".join(sorted(set(text + ALWAYS))))
    worker.subset(font)
    font.flavor = "woff2"
    out = io.BytesIO()
    font.save(out)
    return out.getvalue()


def _face(family: str, weight: str, data: bytes) -> str:
    source = f"data:font/woff2;base64,{base64.b64encode(data).decode()}"
    return f'@font-face{{font-family:"{family}";font-weight:{weight};font-display:swap;src:url({source}) format("woff2")}}'


def missing_glyphs(name: str, text: str) -> set[str]:
    font = TTFont(FONTS / name)
    return {c for c in set(text) if ord(c) > 32 and ord(c) not in font.getBestCmap()}


def font_css(text: str) -> str:
    """Pretendard는 이름 사용 조건 때문에 배포본을 고치지 않고 그대로 쓴다."""
    return "\n".join([
        _face("Gowun Batang", "700", _subset("GowunBatang-Bold.ttf", text)),
        _face("Pretendard", "400", (FONTS / "Pretendard-Regular.subset.woff2").read_bytes()),
        _face("Pretendard", "700", (FONTS / "Pretendard-Bold.subset.woff2").read_bytes()),
        _face("JetBrains Mono", "100 800", _subset("JetBrainsMono.ttf", text)),
    ])
