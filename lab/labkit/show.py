"""업무일지와 점검 결과를 사람이 읽기 좋게 화면에 보여 준다."""
import asyncio
from collections.abc import Awaitable
from typing import TYPE_CHECKING

from rich.console import Console
from rich.markup import escape

from labkit.result import Item
from team import trace

if TYPE_CHECKING:
    from team.lead import Outcome

console = Console(highlight=False)
SOURCES = {"scripted": "대본 응답(모델의 답이 아님)", "recorded": "녹화된 모델 응답", "live": "실제 모델 응답"}
PREVIEW = 70
REFRESH = 0.3  # 초


def say(text: str) -> None:
    """명령어나 주소가 줄 중간에서 잘리지 않게 그대로 출력한다."""
    console.print(text, soft_wrap=True)


def _line(event: dict) -> str | None:
    kind = event["kind"]
    if kind == "send":
        return f"[bold]팀장 → {event['to']}[/]  협조전을 보냄"
    if kind == "state":
        return f"  {event['agent']}  상태: {event['state']}"
    if kind == "tool":
        return f"  {event['agent']}  도구 사용: {event['tool']} {escape(str(event['args'] or ''))}"
    if kind == "blocked":
        return f"  [bold red]{event['agent']}  차단: {escape(str(event['args']))}[/]"
    if kind == "artifact" and event["agent"] != "reviewer":  # 검수 결과는 아래 verdict로 보여 준다
        return f"  {event['agent']}  결과물: {escape(event['text'].strip().partition(chr(10))[0][:PREVIEW])}"
    if kind == "verdict":
        issues = "".join(f"\n      - {escape(issue)}" for issue in event["issues"])
        return "  [bold green]검수: 승인[/]" if event["approved"] else f"  [bold red]검수: 반려[/]{issues}"
    return None


def _print_from(job: str, shown: int) -> int:
    events = trace.read(job)
    for line in filter(None, map(_line, events[shown:])):
        say(line)
    return len(events)


async def follow[T](job: str, work: Awaitable[T]) -> T:
    """일이 진행되는 동안 업무일지를 바로바로 보여 준다."""
    task, shown = asyncio.ensure_future(work), 0
    while not task.done():
        shown = _print_from(job, shown)
        await asyncio.wait([task], timeout=REFRESH)
    _print_from(job, shown)
    return task.result()


def footnote(job: str) -> None:
    """생각한 횟수와 토큰, 그리고 실제 응답인지 녹화인지 항상 밝힌다."""
    thoughts = [e for e in trace.read(job) if e["kind"] == "think"]
    sources = ", ".join(SOURCES[s] for s in sorted({e["source"] for e in thoughts}))
    say(f"생각한 횟수: {len(thoughts)}   사용한 토큰: {trace.tokens_used(job):,}   응답 종류: {sources}")


def answer(job: str, text: str) -> None:
    console.rule()
    say(escape(text))
    console.rule()
    footnote(job)


def outcome(result: "Outcome") -> None:
    answer(result.job, result.report)
    say(f"상태: [bold]{result.status}[/]   업무 번호: {result.job}")
    if not result.review.approved:
        say("[bold red]검수에서 반려된 보고서입니다.[/]")
    if result.status == "결재 대기":
        say(f"승인하려면: uv run lab approve {result.job}")


def items(results: list[Item]) -> None:
    for item in results:
        mark = "[bold green]✔[/]" if item.ok else "[bold red]✘[/]"
        say(f"{mark} {item.name}" + (f"\n    {escape(item.detail)}" if item.detail else ""))


def scores(now: list[Item], before: dict[str, bool] | None) -> None:
    def mark(ok: bool | None) -> str:
        return "  -  " if ok is None else "[green]통과 [/]" if ok else "[red]실패 [/]"

    say("[bold]이전   지금   항목[/]")
    for item in now:
        say(f"{mark((before or {}).get(item.name))}  {mark(item.ok)}  {item.name}")
    say(f"[bold]점수: {sum(i.ok for i in now)} / {len(now)}[/]")
