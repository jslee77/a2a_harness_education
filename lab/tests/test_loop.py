import pytest

from team import loop, trace
from team.errors import AgentStop
from team.llm import Reply
from team.toolbox import NoTools

pytestmark = pytest.mark.anyio


class FakeTools:
    specs = [{"name": "read_doc", "description": "d", "input_schema": {"type": "object"}}]

    def __init__(self):
        self.used = []

    async def call(self, name, args):
        self.used.append((name, args))
        return "내용", False


def asks(*names):
    content = [{"type": "tool_use", "id": f"t{i}", "name": "read_doc", "input": {"name": n}} for i, n in enumerate(names)]
    return Reply("tool_use", content, 10, "scripted")


def says(text):
    return Reply("end_turn", [{"type": "text", "text": text}], 10, "scripted")


def play(monkeypatch, replies):
    seen, queue = [], list(replies)

    async def think(agent, messages, specs, job, **_):
        seen.append(messages)
        return queue.pop(0)

    monkeypatch.setattr(loop, "think", think)
    return seen


async def test_answers_straight_away_without_tools(monkeypatch):
    play(monkeypatch, [says("안녕하세요")])
    assert await loop.run_agent("researcher", "질문", NoTools(), "job-1") == "안녕하세요"


async def test_all_tool_results_return_in_one_message(monkeypatch):
    tools = FakeTools()
    seen = play(monkeypatch, [asks("a.md", "b.md"), says("끝")])
    assert await loop.run_agent("researcher", "질문", tools, "job-1") == "끝"
    assert [m["role"] for m in seen[1]] == ["user", "assistant", "user"]
    assert [r["tool_use_id"] for r in seen[1][2]["content"]] == ["t0", "t1"]
    assert len(tools.used) == 2


async def test_blocked_tool_is_never_run_and_the_model_is_told(monkeypatch):
    tools = FakeTools()
    seen = play(monkeypatch, [asks("confidential/salary.csv"), says("끝")])
    await loop.run_agent("researcher", "질문", tools, "job-1")
    assert tools.used == []
    assert seen[1][2]["content"][0]["is_error"] is True
    assert [e["kind"] for e in trace.read("job-1")] == ["blocked"]


async def test_stops_at_the_step_limit(monkeypatch, set_harness):
    set_harness("max_turns = 12", "max_turns = 2")
    play(monkeypatch, [asks("a.md"), asks("a.md"), says("도달하면 안 됨")])
    with pytest.raises(AgentStop, match="2단계"):
        await loop.run_agent("researcher", "질문", FakeTools(), "job-1")
