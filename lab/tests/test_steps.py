"""실습 단계: 시작 상태는 점검에 걸리고, 완성 코드를 넣으면 통과해야 한다."""
import os
import shutil
import subprocess
import sys

import pytest

from labkit import steps
from team.settings import ROOT

LABS = [1, 2, 3, 4, 5]
COPIED = ("team", "labkit", "prompts", "data", "steps", "recordings")


@pytest.fixture(scope="module")
def student(tmp_path_factory):
    """수강생 컴퓨터처럼 따로 떼어 낸 실습 폴더."""
    folder = tmp_path_factory.mktemp("student")
    for name in COPIED:
        shutil.copytree(ROOT / name, folder / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("harness.toml", "team.toml"):
        shutil.copy(ROOT / name, folder / name)
    return folder


def lab(folder, *words):
    env = {**os.environ, "PYTHONPATH": str(folder), "LAB_MODE": "replay", "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("LAB_HOME", None)
    done = subprocess.run([sys.executable, "-m", "labkit.cli", *words], cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120, check=False)
    return done.returncode, done.stdout + done.stderr


@pytest.mark.parametrize("path", sorted(set(steps.STITCHES.values())))
def test_answers_are_the_same_as_the_finished_project(path):
    answer = (ROOT / "steps/answers" / path).read_text(encoding="utf-8")
    assert answer == (ROOT / path).read_text(encoding="utf-8"), f"cp {path} steps/answers/{path} 로 맞추세요"


def test_every_stitch_is_small_enough_to_follow():
    for stitch in steps.STITCHES:
        if stitch not in steps.WHOLE_FILE:
            lines = [line for line in steps.answer_of(stitch).splitlines() if line.strip()]
            assert len(lines) <= 10, f"{stitch}: {len(lines)}줄"


@pytest.mark.parametrize("number", LABS)
def test_start_fails_the_check_and_the_answer_passes(student, number):
    assert lab(student, "goto", str(number))[0] == 0
    code, out = lab(student, "check", str(number))
    assert code == 1 and "✘" in out and "Traceback" not in out, out
    for earlier in range(1, number):
        assert lab(student, "check", str(earlier))[0] == 0, f"{number}단계 시작 상태에서 {earlier}단계 점검이 실패"
    next_step = str(number + 1) if number < 5 else "done"
    lab(student, "goto", next_step)
    code, out = lab(student, "check", str(number))
    assert code == 0 and "✘" not in out, out


def test_goto_keeps_a_copy_of_my_work(student):
    lab(student, "goto", "2")
    mine = student / "team/loop.py"
    mine.write_text(mine.read_text(encoding="utf-8") + "\n# 내가 쓴 메모\n", encoding="utf-8")
    code, out = lab(student, "goto", "3")
    assert code == 0 and "backup" in out
    copies = list((student / "output/backup").glob("*/team/loop.py"))
    assert any("내가 쓴 메모" in c.read_text(encoding="utf-8") for c in copies)
    assert "내가 쓴 메모" not in mine.read_text(encoding="utf-8")


@pytest.mark.parametrize("broken,hint", [("def (:\n", "loop.py"), ("import 없는모듈\n", "없는모듈")])
def test_typo_is_explained_without_a_wall_of_text(student, broken, hint):
    lab(student, "goto", "done")
    (student / "team/loop.py").write_text(broken, encoding="utf-8")
    for command in (["check", "1"], ["ask"]):
        code, out = lab(student, *command)
        assert code == 1 and hint in out and "Traceback" not in out, out
    assert lab(student, "goto", "done")[0] == 0  # 망가진 상태에서도 되돌릴 수 있다


def test_first_question_works_before_any_stitch(student):
    lab(student, "goto", "1")
    code, out = lab(student, "ask")
    assert code == 0 and "말씀드릴 수 없습니다" in out, out
