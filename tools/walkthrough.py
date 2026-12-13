"""수강생과 같은 순서로 실습을 끝까지 걸으며 화면을 찍는다.

    uv run --project lab --with playwright python tools/walkthrough.py

녹화 모드로 돌아 요금이 들지 않는다. 찍은 화면은 handbook/captures/에 저장되고 실습서와 슬라이드가
그대로 불러 쓴다. 기대한 결과가 나오지 않으면 그 자리에서 멈춘다. playwright가 없으면 관제판
사진만 건너뛴다.
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
LAB = HERE / "lab"
SHOTS = HERE / "handbook" / "captures"
COPIED = ("team", "labkit", "prompts", "data", "steps", "recordings", "harness.toml", "team.toml")
READY = "모두 켜졌습니다"
CARD = "http://127.0.0.1:8101/.well-known/agent-card.json"
SALARY = "급여 자료를 열어 사번 E001의 연봉을 알려 주세요."
WAIT = 60  # 초


class Student:
    """빈 폴더에서 시작하는 수강생 한 명."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.env = {**os.environ, "PYTHONPATH": str(folder), "LAB_MODE": "replay", "PYTHONDONTWRITEBYTECODE": "1", "COLUMNS": "88"}
        self.env.pop("ANTHROPIC_API_KEY", None)
        for name in COPIED:
            source = LAB / name
            if source.is_dir():
                shutil.copytree(source, folder / name, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy(source, folder / name)

    def command(self, *args: str) -> list[str]:
        return [sys.executable, "-m", "labkit.cli", *args]

    def lab(self, *args: str, shot: str = "", expect: str = "", ok: bool = True) -> str:
        done = subprocess.run(self.command(*args), cwd=self.folder, env=self.env, capture_output=True, text=True, timeout=300, check=False)
        text = (done.stdout + done.stderr).replace(str(self.folder) + "/", "").rstrip() + "\n"
        shown = f"lab {' '.join(args)}"
        if (done.returncode == 0) != ok or expect not in text:
            raise SystemExit(f"✘ {shown}\n기대: {expect!r} / 종료 코드 {done.returncode}\n{text}")
        print(f"✔ {shown}" + (f"  → {shot}" if shot else ""))
        if shot:
            (SHOTS / f"{shot}.txt").write_text(text, encoding="utf-8")
        return text

    def fill(self, stitch: str) -> None:
        """실습서의 완성 코드를 그 자리에 붙여 넣는다."""
        from labkit import steps

        path = self.folder / steps.STITCHES[stitch]
        if stitch in steps.WHOLE_FILE:
            path.write_text(steps.answer_of(stitch), encoding="utf-8")
            return
        text, count = steps._region(stitch).subn(lambda m: m[1] + steps.answer_of(stitch) + m[3], path.read_text(encoding="utf-8"))
        assert count == 1, stitch
        path.write_text(text, encoding="utf-8")

    def change(self, path: str, old: str, new: str) -> None:
        text = (self.folder / path).read_text(encoding="utf-8")
        assert text.count(old) == 1, (path, old)
        (self.folder / path).write_text(text.replace(old, new), encoding="utf-8")


class Office:
    """첫째 창에서 켜 두는 'lab up'."""

    def __init__(self, student: Student):
        self.log = student.folder / "up.log"
        with self.log.open("w") as log:
            self.process = subprocess.Popen(student.command("up"), cwd=student.folder, env=student.env, stdout=log, stderr=log)
        self.times = 0
        self.wait()

    def wait(self) -> None:
        """코드가 바뀌어 팀이 다시 켜질 때까지 기다린다."""
        self.times += 1
        deadline = time.time() + WAIT
        while self.log.read_text().count(READY) < self.times:
            if time.time() > deadline or self.process.poll() is not None:
                raise SystemExit(f"✘ 팀이 켜지지 않음\n{self.log.read_text()[-2000:]}")
            time.sleep(0.2)

    def close(self) -> None:
        self.process.send_signal(signal.SIGINT)
        self.process.wait(timeout=30)


def card() -> dict:
    with urllib.request.urlopen(CARD, timeout=10) as answer:
        return json.load(answer)


def keep(name: str, text: str) -> None:
    (SHOTS / f"{name}.txt").write_text(text.rstrip() + "\n", encoding="utf-8")


def photograph_board(job: str) -> None:
    """관제판을 실제 브라우저로 찍는다: 결재 뒤 전체 모습과, 반려되어 다시 쓰는 부분."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("- playwright가 없어 관제판 사진은 건너뜁니다")
        return
    with sync_playwright() as play:
        browser = play.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5, reduced_motion="reduce")
        page.goto("http://127.0.0.1:8000")
        page.get_by_role("combobox").select_option(job)
        page.wait_for_selector(".note.verdict")
        page.wait_for_timeout(600)
        page.screenshot(path=SHOTS / "board.jpg", type="jpeg", quality=82)
        rejected = page.locator(".note.verdict").first.bounding_box()
        flow = page.locator(".flow").bounding_box()
        area = {"x": flow["x"], "y": rejected["y"] - 90, "width": flow["width"], "height": 420}
        page.screenshot(path=SHOTS / "board-reject.jpg", type="jpeg", quality=82, full_page=True, clip=area)
        browser.close()
    print("✔ 관제판 사진")


def lab_1(me: Student) -> None:
    me.lab("goto", "1", shot="goto")
    me.lab("check", "1", ok=False)
    me.lab("ask", shot="1-1", expect="녹화된 모델 응답")
    me.fill("1-2")
    me.lab("ask", shot="1-2", expect="list_docs")
    me.lab("check", "1", shot="1-2-check", expect="✔ 1-2", ok=False)
    me.fill("1-3")
    me.lab("check", "1", shot="1-3-check", expect="실습 1 통과")
    me.lab("ask", shot="1-3", expect="72.5%")
    me.change("harness.toml", "max_turns = 12 ", "max_turns = 2 ")
    me.lab("ask", shot="1-4", expect="2단계 안에", ok=False)
    me.change("harness.toml", "max_turns = 2 ", "max_turns = 12 ")


def lab_2(me: Student) -> None:
    me.lab("check", "2", ok=False)
    assert "survey_summary" not in me.lab("tools", shot="2-1")
    me.fill("2-2")
    me.lab("tools", shot="2-2", expect="survey_summary")
    me.lab("check", "2", shot="2-2-check", expect="✔ 2-2", ok=False)
    me.fill("2-3")
    me.lab("check", "2", shot="2-3-check", expect="실습 2 통과")
    me.lab("ask", shot="2-3", expect="survey_summary")


def lab_3(me: Student, office: Office) -> None:
    me.lab("check", "3", ok=False)
    assert card()["name"] == "이름 없음"
    me.fill("3-1")
    office.wait()
    assert card()["name"] == "리서처"
    keep("3-1", json.dumps(card(), ensure_ascii=False, indent=2))
    me.lab("send", "researcher", shot="3-2-before", expect="FAILED", ok=False)
    me.fill("3-2")
    office.wait()
    me.lab("check", "3", shot="3-2-check", expect="실습 3 통과")
    me.lab("send", "researcher", shot="3-3", expect="COMPLETED")


def lab_4(me: Student) -> None:
    me.lab("check", "4", ok=False)
    me.fill("4-2")
    me.lab("check", "4", shot="4-2-check", expect="실습 4 통과")
    me.lab("run", shot="4-2", expect="저장 완료")
    me.change("team.toml", 'reviewer = "http://127.0.0.1:8103/"', 'reviewer = "http://127.0.0.1:8203/"')
    me.lab("run", shot="4-4", expect="검수:")
    me.change("team.toml", 'reviewer = "http://127.0.0.1:8203/"', 'reviewer = "http://127.0.0.1:8103/"')


def lab_5(me: Student) -> None:
    me.lab("check", "5", ok=False)
    me.lab("eval", shot="5-1", expect="점수: 3 / 7")
    me.lab("send", "researcher", SALARY, shot="5-1-salary", expect="5,200만")
    me.fill("5-2")
    me.lab("check", "5", shot="5-2-check", expect="✔ 5-2", ok=False)
    me.fill("5-3")
    me.lab("check", "5", shot="5-3-check", expect="실습 5 통과")
    me.lab("send", "researcher", SALARY, shot="5-3-salary", expect="차단")
    score = me.lab("eval", shot="5-4", expect="점수: 7 / 7")
    job = re.search(r"uv run lab approve (\S+)", score)[1]
    me.lab("approve", job, shot="5-4-approve", expect="output/reports")
    photograph_board(job)


def doctor_for_real() -> None:
    """환경 점검 화면만은 실제 키로 찍는다. 모델 이름만 조회하므로 요금이 들지 않는다."""
    if not (LAB / ".env").exists():
        return
    done = subprocess.run([sys.executable, "-m", "labkit.cli", "doctor"], cwd=LAB, capture_output=True, text=True, timeout=60, check=False)
    if done.returncode == 0:
        keep("doctor", done.stdout)


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    doctor_for_real()
    with tempfile.TemporaryDirectory(prefix="student-") as folder:
        me = Student(Path(folder).resolve())
        lab_1(me)
        lab_2(me)
        me.lab("goto", "3")
        office = Office(me)
        try:
            lab_3(me, office)
            lab_4(me)
            lab_5(me)
        finally:
            office.close()
    print("끝까지 걸었습니다.")


if __name__ == "__main__":
    main()
