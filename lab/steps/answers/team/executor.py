"""접수창구: A2A로 들어온 협조전을 받아 담당자에게 넘기고 진행 상황을 알린다."""
import logging
from collections.abc import Awaitable, Callable

from a2a.helpers import new_task_from_user_message, new_text_message, new_text_part
from a2a.server.agent_execution import AgentExecutor
from a2a.server.agent_execution.context import RequestContext
from a2a.server.events.event_queue import EventQueue
from a2a.server.tasks.task_updater import TaskUpdater

from team.errors import AgentStop

Work = Callable[[str, str], Awaitable[str]]
logger = logging.getLogger(__name__)


class Desk(AgentExecutor):
    def __init__(self, work: Work):
        self._work = work

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)  # 접수번호를 가장 먼저 알린다
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        try:
            # ▼ 실습 3-2
            await updater.start_work()
            result = await self._work(context.get_user_input(), task.context_id)
            await updater.add_artifact([new_text_part(result)], name="결과물")
            await updater.complete()
            # ▲
        except AgentStop as stop:
            await updater.failed(new_text_message(str(stop)))
        except Exception:
            logger.exception("업무 처리 중 오류")
            await updater.failed(new_text_message("담당자 쪽에서 오류가 났습니다. output/logs 폴더의 기록을 확인하세요."))

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        await TaskUpdater(event_queue, context.task_id, context.context_id).cancel()
