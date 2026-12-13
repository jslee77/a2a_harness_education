import pytest
from starlette.testclient import TestClient

from labkit import board
from team import lead, trace
from team.review import Review

OWN = {"host": "127.0.0.1:8000", "origin": "http://127.0.0.1:8000"}


@pytest.fixture
def web():
    return TestClient(board.app, base_url="http://127.0.0.1:8000")


def play(job="job-1", approved=True):
    """보고서 한 건이 결재 직전까지 간 일지를 만든다."""
    trace.record(job, "lead", "send", to="researcher", text="요청")
    trace.record(job, "researcher", "state", state="COMPLETED", task="t")
    trace.record(job, "lead", "send", to="writer", text="메모")
    trace.record(job, "writer", "state", state="COMPLETED", task="t")
    trace.record(job, "lead", "send", to="reviewer", text="보고서")
    trace.record(job, "reviewer", "verdict", approved=approved, issues=[] if approved else ["출처"])


def stamps(job="job-1"):
    return {s["name"]: s["mark"] for s in board.stamps(trace.read(job))}


def test_stamps_follow_the_work():
    assert stamps() == {"조사": "", "작성": "", "검수": "", "결재": ""}
    trace.record("job-1", "lead", "send", to="researcher", text="요청")
    assert stamps()["조사"] == "진행"
    play()
    assert stamps() == {"조사": "완료", "작성": "완료", "검수": "승인", "결재": ""}
    lead.submit("job-1", "보고서", Review(True))
    assert stamps()["결재"] == "대기"
    lead.approve("job-1")
    assert stamps()["결재"] == "승인"


def test_rejection_and_failure_have_their_own_marks():
    play(approved=False)
    assert stamps()["검수"] == "반려"
    trace.record("job-2", "lead", "send", to="researcher", text="요청")
    trace.record("job-2", "researcher", "state", state="FAILED", task="t")
    assert stamps("job-2")["조사"] == "중단"


def test_filing_without_a_person_is_marked_as_such(set_harness):
    set_harness("approval_on = true", "approval_on = false")
    play()
    lead.submit("job-1", "보고서", Review(True))
    assert stamps()["결재"] == "생략"


def test_status_shows_latest_job_safeguards_and_report(web):
    play("job-1")
    play("job-2")
    lead.submit("job-2", "# 보고서 본문", Review(True))
    body = web.get("/api/status").json()
    assert body["job"] == "job-2" and body["jobs"] == ["job-2", "job-1"]
    assert body["report"].startswith("# 보고서 본문") and body["waiting"] is True
    assert body["harness"]["permission_on"] is True and body["tokens"] == 0
    assert web.get("/api/status?job=job-1").json()["job"] == "job-1"


def test_empty_board_and_odd_job_names_are_fine(web):
    assert web.get("/api/status").json()["job"] is None
    play()
    assert web.get("/api/status?job=../../.env").json()["report"] == ""


def test_a_person_can_approve_from_the_board(web, home):
    play()
    lead.submit("job-1", "보고서", Review(True))
    assert web.post("/api/approve", json={"job": "job-1"}, headers=OWN).status_code == 200
    assert (home / "output/reports/job-1.md").exists()
    again = web.post("/api/approve", json={"job": "job-1"}, headers=OWN)
    assert again.status_code == 400 and "대기" in again.json()["error"]


@pytest.mark.parametrize("headers", [{"origin": "http://evil.example"}, {}])
def test_other_sites_cannot_approve(web, headers):
    play()
    lead.submit("job-1", "보고서", Review(True))
    assert web.post("/api/approve", json={"job": "job-1"}, headers=headers).status_code == 403


def test_requests_for_other_host_names_are_refused(web):
    assert web.get("/api/status", headers={"host": "evil.example"}).status_code == 400


@pytest.mark.parametrize("body", [b"", b"[]", b'{"job": 3}'])
def test_malformed_approval_is_refused(web, body):
    assert web.post("/api/approve", content=body, headers=OWN).status_code == 400


def test_page_is_served_with_a_strict_policy(web):
    page = web.get("/")
    assert page.status_code == 200 and "결재" in page.text
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert web.get("/page/board.js").status_code == 200


def test_broken_settings_are_shown_instead_of_crashing(web, home):
    (home / "harness.toml").write_text("max_turns = = 3", encoding="utf-8")
    body = web.get("/api/status").json()
    assert body["harness"] is None and "harness.toml" in body["problem"]
