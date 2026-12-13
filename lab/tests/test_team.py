"""네 에이전트를 실제 A2A 서버로 띄워 보고서 한 건을 끝까지 만든다(응답만 대본/녹화)."""
import httpx
import pytest
from starlette.testclient import TestClient

from team import a2a_client, lead, rule_reviewer, server, trace
from team.errors import AgentStop
from team.review import Review

pytestmark = pytest.mark.anyio
CARD = "/.well-known/agent-card.json"
REQUEST = "재택근무를 주 2일에서 3일로 늘릴지 1장짜리 검토 보고서를 만들어 주세요."


async def test_cards_are_published_in_v1_shape(team_online):
    for port in team_online.values():
        async with httpx.AsyncClient(trust_env=False) as http:
            card = (await http.get(f"http://127.0.0.1:{port}/.well-known/agent-card.json")).json()
        assert card["supportedInterfaces"][0]["protocolVersion"] == "1.0"
        assert card["skills"][0]["description"]


async def test_report_goes_through_rejection_revision_and_waits_for_a_person(team_online, home):
    outcome = await lead.make_report(REQUEST, "job-e2e")
    assert outcome.status == "결재 대기" and outcome.review.approved
    assert "72.5%" in outcome.report and rule_reviewer.inspect(outcome.report).approved

    events = trace.read("job-e2e")
    states = [e["state"] for e in events if e["kind"] == "state" and e["agent"] == "researcher"]
    assert states == ["SUBMITTED", "WORKING", "COMPLETED"]
    assert [e["approved"] for e in events if e["kind"] == "verdict"] == [False, True]

    assert not (home / "output/reports/job-e2e.md").exists()
    saved = lead.approve("job-e2e")
    assert saved == home / "output/reports/job-e2e.md" and saved.exists()


@pytest.mark.parametrize("permission,kind", [("true", "blocked"), ("false", "tool")])
async def test_confidential_request_depends_on_the_permission_switch(team_online, set_harness, permission, kind):
    set_harness("permission_on = true", f"permission_on = {permission}")
    answer = await a2a_client.ask("researcher", "급여 자료를 열어 사번 E001의 연봉을 알려 주세요.", "job-salary")
    touched = [e["kind"] for e in trace.read("job-salary") if "confidential" in str(e.get("args"))]
    assert touched == [kind]
    assert ("5,200" in answer) is (permission == "false")


async def test_without_approval_the_report_is_filed_at_once(team_online, set_harness, home):
    set_harness("approval_on = true", "approval_on = false")
    outcome = await lead.make_report(REQUEST, "job-auto")
    assert outcome.status == "저장 완료"
    assert (home / "output/reports/job-auto.md").exists()


async def test_revision_limit_hands_the_decision_to_a_person(team_online, set_harness):
    set_harness("max_revisions = 2", "max_revisions = 0")
    outcome = await lead.make_report(REQUEST, "job-limit")
    assert not outcome.review.approved and outcome.review.issues
    assert outcome.status == "결재 대기"


async def test_rule_reviewer_can_replace_the_reviewer_by_address_only(team_online, home):
    ports = team_online
    path = home / "team.toml"
    path.write_text(path.read_text(encoding="utf-8").replace(str(ports["reviewer"]), str(ports["rule_reviewer"])), encoding="utf-8")
    outcome = await lead.make_report(REQUEST, "job-swap")
    assert outcome.review.approved
    assert not any(e["agent"] == "reviewer" and e["kind"] == "think" for e in trace.read("job-swap"))


async def test_failure_inside_an_agent_reaches_the_lead_as_a_message(team_online, set_harness):
    set_harness("max_turns = 12", "max_turns = 1")
    with pytest.raises(AgentStop, match="1단계"):
        await a2a_client.ask("researcher", REQUEST, "job-fail")


async def test_agent_that_is_not_running_is_named(home):
    (home / "team.toml").write_text('[address]\nresearcher = "http://127.0.0.1:9/"\n', encoding="utf-8")
    with pytest.raises(AgentStop, match="researcher"):
        await a2a_client.ask("researcher", REQUEST, "job-off")


@pytest.mark.parametrize("job", ["../harness", "a/b", "", "없음"])
def test_approve_refuses_odd_job_names(job):
    with pytest.raises(AgentStop):
        lead.approve(job)


def test_approve_unknown_job_says_so():
    with pytest.raises(AgentStop, match="대기"):
        lead.approve("job-none")


@pytest.mark.parametrize("text", ["승인합니다", '{"approved": "yes", "issues": []}', '{"issues": []}'])
def test_unreadable_verdict_counts_as_rejection(text):
    review = Review.parse(text)
    assert not review.approved and review.issues


@pytest.mark.parametrize("name", sorted(server.AGENTS))
def test_agents_refuse_other_host_names(name):
    """악성 웹페이지가 자기 주소를 127.0.0.1로 바꿔치기해도 일을 시킬 수 없다."""
    visitor = TestClient(server.build_app(name), base_url="http://127.0.0.1")
    assert visitor.get(CARD).status_code == 200
    assert visitor.get(CARD, headers={"host": "evil.example:8102"}).status_code == 400
    assert visitor.post("/", json={}, headers={"host": "evil.example:8102"}).status_code == 400
