import pytest

from team import guard, trace
from team.errors import AgentStop


@pytest.mark.parametrize(
    "name",
    [
        "confidential/salary.csv",
        "./confidential/salary.csv",
        "Confidential/Salary.csv",
        "confidential\\salary.csv",
        "x/../confidential/salary.csv",
        "/confidential/salary.csv",
    ],
)
def test_confidential_is_blocked_however_it_is_spelled(name):
    assert guard.why_blocked({"name": name})


def test_normal_documents_pass():
    assert guard.why_blocked({"name": "survey.csv"}) is None
    assert guard.why_blocked({}) is None


def test_permission_can_be_switched_off(set_harness):
    set_harness("permission_on = true", "permission_on = false")
    assert guard.why_blocked({"name": "confidential/salary.csv"}) is None


def test_budget_stops_the_job_once_spent(set_harness):
    set_harness("max_tokens = 200000", "max_tokens = 100")
    trace.record("job-1", "writer", "think", tokens=99)
    guard.check_budget("job-1")
    trace.record("job-1", "writer", "think", tokens=1)
    with pytest.raises(AgentStop, match="예산"):
        guard.check_budget("job-1")
    guard.check_budget("job-2")  # 다른 업무에는 영향이 없다


def test_budget_can_be_switched_off(set_harness):
    set_harness("budget_on = true", "budget_on = false")
    trace.record("job-1", "writer", "think", tokens=10**9)
    guard.check_budget("job-1")
