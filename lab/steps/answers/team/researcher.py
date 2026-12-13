"""리서처: 사내 문서를 찾아 읽고 사실과 출처를 정리한다."""
from team.loop import run_agent
from team.toolbox import LocalTools, company_docs  # noqa: F401  실습 2-3에서 하나를 골라 씁니다


async def work(task: str, job: str) -> str:
    # ▼ 실습 2-3
    async with company_docs() as tools:
        return await run_agent("researcher", task, tools, job)
    # ▲
