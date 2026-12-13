# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py>=4,<5", "pygments>=2.19,<3", "fonttools>=4.60,<5", "brotli>=1.1,<2"]
# ///
"""강의 자료를 만든다.   uv run tools/build.py [handbook] [slides] [handouts] [dist]   (생략하면 모두)"""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from include import ROOT, BuildError

PARTS = ("handbook", "slides", "handouts", "dist")


def main() -> None:
    wanted = sys.argv[1:] or PARTS
    if unknown := set(wanted) - set(PARTS):
        raise SystemExit(f"모르는 이름입니다: {', '.join(unknown)}. 쓸 수 있는 이름: {', '.join(PARTS)}")
    for name in wanted:
        try:
            made = importlib.import_module(name).build()
        except BuildError as error:
            raise SystemExit(f"✘ {name}: {error}") from None
        for path in made if isinstance(made, list) else [made]:
            print(f"✔ {name}: {path.relative_to(ROOT)} ({path.stat().st_size / 1024:,.0f}KB)")


if __name__ == "__main__":
    main()
