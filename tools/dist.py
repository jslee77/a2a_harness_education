"""수강생에게 나눠 줄 압축 파일. 실습 1의 시작 상태이며, 키와 개인 기록이 섞이면 만들지 않는다."""
import json
import re
import subprocess
import zipfile
from pathlib import Path

from include import ROOT, BuildError

LAB = ROOT / "lab"
TOP = "report-team"
WHEN = (2026, 1, 1, 0, 0, 0)  # 내용이 같으면 압축 파일도 같도록 시각을 고정한다
FILES = (
    "README.md", "CLAUDE.md", ".env.example", ".gitignore", ".python-version", ".claude/settings.json",
    "pyproject.toml", "uv.lock", "harness.toml", "team.toml",
)
FOLDERS = ("data", "labkit", "prompts", "recordings", "steps", "team")
SKIP = re.compile(r"__pycache__|\.DS_Store")
PRIVATE = re.compile(rb"sk-ant-[\w-]{8,}|/(?:Users|home)/\w+|C:\\{1,2}Users|[\w.+-]+@[\w-]+\.(?:com|net|kr)")


def _start_files() -> dict[str, str]:
    """실습 1을 시작할 때의 빈칸 파일들. 실습 프로그램에게 물어본다."""
    code = "import json; from labkit import steps; print(json.dumps(steps.start_files(1)))"
    done = subprocess.run(["uv", "run", "--quiet", "--directory", str(LAB), "python", "-c", code], capture_output=True, text=True, check=False)
    if done.returncode:
        raise BuildError(f"실습 시작 상태를 만들지 못했습니다.\n{done.stderr[-800:]}")
    return json.loads(done.stdout)


def _collect() -> dict[str, bytes]:
    inside = [p.relative_to(LAB).as_posix() for folder in FOLDERS for p in sorted((LAB / folder).rglob("*")) if p.is_file()]
    files = {name: (LAB / name).read_bytes() for name in (*FILES, *inside) if not SKIP.search(name)}
    blanks = {name: text.encode() for name, text in _start_files().items()}
    if missing := set(blanks) - set(files):
        raise BuildError(f"배포 목록에 없는 실습 파일: {missing}")
    return {**files, **blanks, "handbook.html": (ROOT / "handbook" / "index.html").read_bytes()}


def _check(files: dict[str, bytes]) -> None:
    for name, data in files.items():
        if not name.isascii():
            raise BuildError(f"Windows에서 깨질 수 있는 파일 이름입니다: {name}")
        if Path(name).name.startswith(".env") and name != ".env.example":
            raise BuildError("키가 든 .env는 배포할 수 없습니다.")
        if found := PRIVATE.search(data):
            raise BuildError(f"{name}에 개인 정보로 보이는 글이 있습니다: {found[0][:12]!r}…")


def build() -> Path:
    files = _collect()
    _check(files)
    out = ROOT / "dist" / f"{TOP}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as box:
        for name in sorted(files):
            box.writestr(zipfile.ZipInfo(f"{TOP}/{name}", WHEN), files[name], zipfile.ZIP_DEFLATED)
    print(f"  파일 {len(files)}개")
    return out
