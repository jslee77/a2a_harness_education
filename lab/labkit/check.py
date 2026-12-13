"""단계별 점검: 모델을 부르지 않고(과금 없음) 채운 코드가 제대로 움직이는지 확인한다."""
import importlib
from collections.abc import Awaitable, Callable
from types import SimpleNamespace
from unittest.mock import patch

from labkit.result import Item
from team.errors import AgentStop
from team.llm import PROMPTS, Reply
from team.settings import load_harness

JOB = "job-check"
REJECTED = '{"approved": false, "issues": ["출처를 붙이세요"]}'
APPROVED = '{"approved": true, "issues": []}'


def _reply(*blocks: dict) -> Reply:
    reason = "tool_use" if blocks[0]["type"] == "tool_use" else "end_turn"
    return Reply(reason, list(blocks), 0, "scripted")


class _PretendTools:
    """쓰인 도구를 기억하는 가짜 도구 상자."""

    specs = [{"name": "read_doc", "description": "", "input_schema": {"type": "object"}}]

    def __init__(self):
        self.used: list[str] = []

    async def call(self, name: str, args: dict) -> tuple[str, bool]:
        self.used = [*self.used, name]
        return "문서 내용", False


async def _prompt_1_2() -> str:
    text = (PROMPTS / "researcher.md").read_text(encoding="utf-8")
    rules = [line for line in text.splitlines() if line.startswith("- ")]
    if len(rules) < 4:
        return f"'- '로 시작하는 규칙이 {len(rules)}줄입니다. 네 줄을 채워 주세요."
    return "" if "출처" in text else "출처를 붙이라는 규칙이 없습니다."


async def _loop_1_3() -> str:
    loop = importlib.import_module("team.loop")
    seen: list[list[dict]] = []
    replies = [_reply({"type": "tool_use", "id": "t1", "name": "read_doc", "input": {}}), _reply({"type": "text", "text": "끝"})]

    async def think(_agent, messages, *_args, **_kwargs):
        seen.append(messages)
        return replies[len(seen) - 1]

    tools = _PretendTools()
    with patch.object(loop, "think", think), patch.object(loop.trace, "record"):
        answer = await loop.run_agent("researcher", "질문", tools, JOB)
    if not tools.used:
        return "모델이 도구를 쓰겠다고 했는데 실행되지 않았습니다."
    if answer != "끝":
        return "도구를 쓴 뒤 다시 생각해서 마지막 답을 돌려줘야 합니다."
    return "" if len(seen[1]) == 3 else "모델의 말과 도구 결과를 둘 다 대화에 덧붙여야 합니다."


async def _server_2_2() -> str:
    from mcp import Client

    server = importlib.import_module("team.docs_server").server
    async with Client(server) as client:
        names = {tool.name for tool in (await client.list_tools()).tools}
        if "survey_summary" not in names:
            return "survey_summary 도구가 목록에 없습니다. @server.tool() 줄을 확인하세요."
        result = await client.call_tool("survey_summary", {})
    text = " ".join(part.text for part in result.content if part.type == "text")
    return "" if "72.5" in text else f"응답률이 72.5%가 아닙니다: {text}"


async def _researcher_2_3() -> str:
    loop, researcher = importlib.import_module("team.loop"), importlib.import_module("team.researcher")
    offered: list[str] = []

    async def think(_agent, _messages, specs, *_args, **_kwargs):
        offered.extend(spec["name"] for spec in specs)
        return _reply({"type": "text", "text": "끝"})

    with patch.object(loop, "think", think):
        await researcher.work("질문", JOB)
    return "" if "survey_summary" in offered else "아직 MCP 서버가 아니라 프로그램 안의 도구를 쓰고 있습니다."


async def _card_3_1() -> str:
    card = importlib.import_module("team.cards").researcher("http://127.0.0.1:8101/")
    blanks = [label for label, value in (("description", card.description), ("skill", card.skills[0].name)) if not value.strip()]
    if blanks or card.name == "이름 없음":
        return f"명함에 빈칸이 있습니다: {', '.join(blanks) or 'name'}"
    return ""


async def _desk_3_2() -> str:
    from a2a.helpers import new_text_message
    from a2a.types import Role, TaskState

    executor = importlib.import_module("team.executor")
    events = []

    async def work(_text, _job):
        return "조사 메모"

    async def enqueue_event(event):
        events.append(event)

    message = new_text_message("질문", context_id=JOB, role=Role.ROLE_USER)
    context = SimpleNamespace(current_task=None, message=message, get_user_input=lambda: "질문")
    await executor.Desk(work).execute(context, SimpleNamespace(enqueue_event=enqueue_event))
    states = [TaskState.Name(e.status.state) for e in events if type(e).__name__ == "TaskStatusUpdateEvent"]
    if "TASK_STATE_FAILED" in states:
        return "일을 처리하는 네 줄이 아직 비어 있거나 오류가 납니다."
    if not any(type(e).__name__ == "TaskArtifactUpdateEvent" for e in events):
        return "결과물을 붙이는 줄(add_artifact)이 빠졌습니다."
    return "" if states == ["TASK_STATE_WORKING", "TASK_STATE_COMPLETED"] else "시작(start_work)과 완료(complete)를 차례로 알려야 합니다."


async def _play_lead(verdicts: list[str]) -> list[tuple[str, str]]:
    """가짜 팀원들과 함께 팀장을 움직여 보고, 누구에게 무엇을 보냈는지 돌려준다."""
    lead = importlib.import_module("team.lead")
    sent: list[tuple[str, str]] = []

    async def ask(agent, text, _job):
        sent.append((agent, text))
        reviews = sum(name == "reviewer" for name, _ in sent)
        return {"researcher": "메모내용", "writer": "보고서내용"}.get(agent) or verdicts[min(reviews, len(verdicts)) - 1]

    with patch.object(lead, "ask", ask), patch.object(lead.trace, "record"), patch.object(lead, "submit"):
        await lead.make_report("요청", JOB)
    return sent


async def _order_4_2() -> str:
    sent = await _play_lead([APPROVED])
    if [agent for agent, _ in sent] != ["researcher", "writer", "reviewer"]:
        return f"리서처, 작성자, 검수자 순서로 한 번씩 맡겨야 합니다. 지금 순서: {[a for a, _ in sent]}"
    if "메모내용" not in sent[1][1]:
        return "작성자에게 리서처의 조사 메모를 함께 보내야 합니다."
    return "" if "보고서내용" in sent[2][1] else "검수자에게 작성자의 보고서를 보내야 합니다."


async def _revise_5_2() -> str:
    sent = await _play_lead([REJECTED, APPROVED])
    writers = [text for agent, text in sent if agent == "writer"]
    if len(writers) != 2:
        return f"한 번 반려되면 작성자가 총 2번 써야 하는데 {len(writers)}번 썼습니다."
    if "출처를 붙이세요" not in writers[1]:
        return "다시 쓸 때 검수자의 지적 사항을 작성자에게 알려 줘야 합니다."
    endless = [agent for agent, _ in await _play_lead([REJECTED])]
    limit = 1 + load_harness().max_revisions
    return "" if endless.count("writer") == limit else "계속 반려되면 max_revisions 횟수에서 멈춰야 합니다."


async def _switches_5_3() -> str:
    harness = load_harness()
    switches = {"budget_on": harness.budget_on, "permission_on": harness.permission_on, "approval_on": harness.approval_on}
    off = [name for name, on in switches.items() if not on]
    return f"아직 꺼져 있습니다: {', '.join(off)}" if off else ""


Check = Callable[[], Awaitable[str]]
CHECKS: dict[int, list[tuple[str, Check]]] = {
    1: [("1-2 업무 지시서", _prompt_1_2), ("1-3 생각하고 도구 쓰기 반복", _loop_1_3)],
    2: [("2-2 설문 집계 도구", _server_2_2), ("2-3 MCP 서버 연결", _researcher_2_3)],
    3: [("3-1 리서처의 명함", _card_3_1), ("3-2 협조전 접수창구", _desk_3_2)],
    4: [("4-2 세 사람에게 일 맡기기", _order_4_2)],
    5: [("5-2 반려되면 다시 쓰기", _revise_5_2), ("5-3 예산·권한·결재 켜기", _switches_5_3)],
}


async def _run(name: str, check: Check) -> Item:
    try:
        problem = await check()
    except (SyntaxError, ImportError):
        raise  # 파일이 열리지도 않는 오타는 명령 화면에서 위치와 함께 설명한다
    except AgentStop as stop:
        problem = str(stop)
    except Exception as error:  # 수강생 코드에서 나는 모든 오류를 설명으로 바꾼다
        problem = f"실행 중 오류: {type(error).__name__}: {error}"
    return Item(name, not problem, problem)


async def examine(lab: int) -> list[Item]:
    return [await _run(name, check) for name, check in CHECKS[lab]]
