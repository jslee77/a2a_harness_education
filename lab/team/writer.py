"""작성자: 조사 메모를 받아 한 장짜리 보고서를 쓴다."""
from team.loop import run_agent
from team.review import REVISION_MARK
from team.toolbox import NoTools


async def work(task: str, job: str) -> str:
    scene = "writer-revise" if REVISION_MARK in task else "writer"
    return await run_agent("writer", task, NoTools(), job, scene=scene)
