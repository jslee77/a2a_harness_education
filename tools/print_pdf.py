"""슬라이드와 유인물을 PDF로 만든다. 크롬이 필요하다.

실행: uv run --with playwright python tools/print_pdf.py
"""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SETTLE = 1500  # 글꼴과 장 배치가 자리 잡을 시간(밀리초)
TARGETS = {
    "slides/slides.pdf": ("slides/index.html", "?print-pdf"),
    "handouts/terms.pdf": ("handouts/terms.html", ""),
    "handouts/worksheet.pdf": ("handouts/worksheet.html", ""),
}


def main() -> None:
    with sync_playwright() as tool:
        browser = tool.chromium.launch(channel="chrome")
        for made, (source, query) in TARGETS.items():
            page = browser.new_page()
            page.goto((ROOT / source).as_uri() + query)
            page.wait_for_timeout(SETTLE)
            page.pdf(path=ROOT / made, prefer_css_page_size=True, print_background=True)
            page.close()
            print(f"✔ {made}")
        browser.close()


if __name__ == "__main__":
    main()
