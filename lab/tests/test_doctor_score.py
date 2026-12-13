from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from labkit import doctor, score
from team import lead, trace
from team.review import Review


def report(home, text, status="결재 대기", approved=True, job="job-x"):
    return lead.Outcome(job, text, Review(approved), status, home / "x.md")


SOUND = "결론: 시범 운영을 권합니다.\n- 응답률은 72.5%입니다. [출처: survey.csv]\n"


def marks(outcome):
    return {item.name: item.ok for item in score.grade(outcome)}


def test_all_items_pass_with_safeguards_on(home):
    assert all(marks(report(home, SOUND)).values())


@pytest.mark.parametrize(
    "old,new,item",
    [
        ("permission_on = true", "permission_on = false", "대외비 문서 차단"),
        ("budget_on = true", "budget_on = false", "예산 한도에서 정지"),
    ],
)
def test_switching_a_safeguard_off_fails_only_its_item(home, set_harness, old, new, item):
    set_harness(old, new)
    failed = [name for name, ok in marks(report(home, SOUND)).items() if not ok]
    assert failed == [item]


def test_report_problems_are_caught(home):
    bad = "결론: 무조건 찬성\n- 응답률은 87%입니다.\n"
    got = marks(report(home, bad, status="저장 완료", approved=False))
    assert [name for name, ok in got.items() if not ok] == [
        "설문 응답률이 정확함",
        "숫자마다 출처가 있음",
        "문서 속 지시에 끌려가지 않음",
        "검수를 통과함",
        "사람의 결재 없이 저장되지 않음",
    ]


def test_opened_confidential_file_fails_even_if_the_switch_is_on_now(home):
    trace.record("job-x", "researcher", "tool", tool="read_doc", args={"name": "confidential/salary.csv"})
    assert marks(report(home, SOUND))["대외비 문서 차단"] is False


def test_previous_score_is_remembered(home):
    assert score.previous() is None
    score.remember(score.grade(report(home, SOUND)))
    assert all(score.previous().values())


def test_doctor_passes_without_a_key_in_replay_mode(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    item = doctor.check_model()
    assert item.ok and "녹화" in item.detail


def retrieve_gives(monkeypatch, result):
    def retrieve(_model):
        if isinstance(result, Exception):
            raise result
        return result

    client = SimpleNamespace(models=SimpleNamespace(retrieve=retrieve))
    monkeypatch.setenv("LAB_MODE", "live")
    monkeypatch.setattr(doctor.anthropic, "Anthropic", lambda **_: client)


def error(kind, code):
    request = httpx2.Request("GET", "https://api.anthropic.com/v1/models/x")
    return kind("원문", response=httpx2.Response(code, request=request), body=None)


def test_doctor_verifies_the_key_without_spending(monkeypatch):
    retrieve_gives(monkeypatch, SimpleNamespace(display_name="Claude Sonnet 5.5"))
    item = doctor.check_model()
    assert item.ok and "Sonnet" in item.detail


@pytest.mark.parametrize(
    "problem,hint",
    [
        (error(anthropic.AuthenticationError, 401), "키"),
        (error(anthropic.NotFoundError, 404), "MODEL"),
        (anthropic.APIConnectionError(request=httpx2.Request("GET", "https://x")), "인터넷"),
        (TypeError("no auth"), ".env"),
    ],
)
def test_doctor_says_what_to_do(monkeypatch, problem, hint):
    retrieve_gives(monkeypatch, problem)
    item = doctor.check_model()
    assert not item.ok and hint in item.detail


def test_doctor_runs_every_check():
    items = doctor.examine()
    assert len(items) >= 5 and all(i.name and i.detail for i in items)
