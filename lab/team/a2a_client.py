"""다른 에이전트에게 협조전을 보내고 결과물을 받는다."""
import httpx
from a2a.client import ClientConfig, create_client
from a2a.client.errors import A2AClientError
from a2a.helpers import get_artifact_text, get_message_text, new_text_message
from a2a.types import Role, SendMessageRequest, TaskState

from team import trace
from team.errors import AgentStop
from team.settings import address_of

ANSWER_TIMEOUT = 600  # 생각이 길어질 수 있어 넉넉히 기다린다(초)
CONNECT_TIMEOUT = 5
STATE_PREFIX = "TASK_STATE_"


async def ask(agent: str, text: str, job: str) -> str:
    """agent에게 text를 보내고 결과물(Artifact)의 글을 돌려준다."""
    url = address_of(agent)
    trace.record(job, "lead", "send", to=agent, text=text)
    message = new_text_message(text, context_id=job, role=Role.ROLE_USER)
    timeout = httpx.Timeout(ANSWER_TIMEOUT, connect=CONNECT_TIMEOUT)
    try:
        async with httpx.AsyncClient(timeout=timeout, trust_env=False) as http:
            client = await create_client(url, ClientConfig(httpx_client=http))
            events = client.send_message(SendMessageRequest(message=message))
            return await _collect(agent, events, job)
    except (A2AClientError, httpx.HTTPError) as error:
        raise AgentStop(f"{agent}에게 연결하지 못했습니다 ({url}). 'uv run lab up'으로 팀을 켰는지 확인하세요.") from error


async def _collect(agent: str, events, job: str) -> str:
    result = ""
    async for event in events:
        if event.HasField("artifact_update"):
            result = get_artifact_text(event.artifact_update.artifact)
            trace.record(job, agent, "artifact", text=result)
        elif event.HasField("task"):
            _note_state(agent, event.task.status, job, event.task.id)
        elif event.HasField("status_update"):
            _note_state(agent, event.status_update.status, job, event.status_update.task_id)
    if not result:
        raise AgentStop(f"{agent}가 결과물 없이 일을 끝냈습니다.")
    return result


def _note_state(agent: str, status, job: str, task_id: str) -> None:
    state = TaskState.Name(status.state).removeprefix(STATE_PREFIX)
    trace.record(job, agent, "state", state=state, task=task_id)
    if state in ("FAILED", "REJECTED", "CANCELED"):
        reason = get_message_text(status.message) or "이유를 알 수 없습니다."
        raise AgentStop(f"{agent}: {reason}")
