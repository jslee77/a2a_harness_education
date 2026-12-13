from pathlib import Path

import pytest

from team.rule_reviewer import inspect

GOOD = "# 검토 보고서\n- 설문 응답률은 72.5%다. [출처: survey.csv]\n- 반대 근거: 거래처 방문. [출처: minutes-2026-11.md]\n"
REAL = sorted((Path(__file__).parent / "real_reports").glob("*.md"))


def test_clean_report_passes():
    assert inspect(GOOD).approved


@pytest.mark.parametrize("path", REAL, ids=lambda p: p.stem)
def test_sound_reports_written_by_real_models_pass(path):
    """2026-12-13 실측에서 나온 보고서. 사람이 원본과 대조해 이상이 없음을 확인했다."""
    review = inspect(path.read_text(encoding="utf-8"))
    assert review.approved, review.issues


@pytest.mark.parametrize(
    "report,word",
    [
        (GOOD.replace("72.5%", "87%"), "응답률"),
        (GOOD + "- 월 430만원을 아낀다.\n", "출처"),
        (GOOD + "결론: 무조건 찬성\n", "무조건"),
    ],
)
def test_each_rule_names_the_problem(report, word):
    review = inspect(report)
    assert not review.approved
    assert any(word in issue for issue in review.issues)
