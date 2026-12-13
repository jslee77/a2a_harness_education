"""검수자: 작성자의 말만 믿지 않고 원본 문서를 직접 열어 확인한다."""
from team.loop import run_agent
from team.review import REVISION_MARK, VERDICT_SCHEMA
from team.toolbox import company_docs


async def work(task: str, job: str) -> str:
    scene = "reviewer-again" if REVISION_MARK in task else "reviewer"
    async with company_docs() as tools:
        return await run_agent("reviewer", task, tools, job, scene=scene, schema=VERDICT_SCHEMA)
