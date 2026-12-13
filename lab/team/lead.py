"""팀장: 정해진 순서로 일을 맡기고, 반려되면 다시 쓰게 하고, 마지막에 결재를 올린다."""
import re
from dataclasses import dataclass
from pathlib import Path

from team import trace
from team.a2a_client import ask
from team.errors import AgentStop
from team.review import REVISION_MARK, Review
from team.settings import load_harness, output_dir

JOB_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")


@dataclass(frozen=True)
class Outcome:
    job: str
    report: str
    review: Review
    status: str
    path: Path


async def make_report(request: str, job: str) -> Outcome:
    _check_name(job)
    # ▼ 실습 4-2
    memo = await ask("researcher", request, job)
    report = await ask("writer", f"[요청]\n{request}\n\n[조사 메모]\n{memo}", job)
    review = await inspect(request, report, job)
    # ▲

    # ▼ 실습 5-2
    for _ in range(load_harness().max_revisions):
        if review.approved:
            break
        issues = "\n".join(f"- {issue}" for issue in review.issues)
        order = f"{REVISION_MARK} 지적 사항을 고쳐 다시 써 주세요.\n{issues}"
        report = await ask("writer", f"{order}\n\n[조사 메모]\n{memo}\n\n[이전 보고서]\n{report}", job)
        review = await inspect(f"{REVISION_MARK} {request}", report, job)
    # ▲
    return submit(job, report, review)


async def inspect(request: str, report: str, job: str) -> Review:
    review = Review.parse(await ask("reviewer", f"[요청]\n{request}\n\n[보고서]\n{report}", job))
    trace.record(job, "reviewer", "verdict", approved=review.approved, issues=list(review.issues))
    return review


def submit(job: str, report: str, review: Review) -> Outcome:
    """결재가 켜져 있으면 대기함에, 꺼져 있으면 곧바로 완료함에 넣는다."""
    waiting = load_harness().approval_on
    status, folder = ("결재 대기", "pending") if waiting else ("저장 완료", "reports")
    path = output_dir() / folder / f"{job}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report + "\n", encoding="utf-8")
    trace.record(job, "lead", "submit", status=status)
    return Outcome(job, report, review, status, path)


def approve(job: str) -> Path:
    """사람이 승인하면 대기함의 보고서를 완료함으로 옮긴다."""
    _check_name(job)
    waiting, done = output_dir() / "pending" / f"{job}.md", output_dir() / "reports" / f"{job}.md"
    if not waiting.exists():
        raise AgentStop(f"결재 대기 중인 보고서가 없습니다: {job}")
    done.parent.mkdir(parents=True, exist_ok=True)
    waiting.replace(done)
    trace.record(job, "사람", "approve")
    return done


def _check_name(job: str) -> None:
    if not JOB_NAME.fullmatch(job):
        raise AgentStop("업무 번호는 영어 소문자, 숫자, -(빼기)로만 되어 있어야 합니다.")
