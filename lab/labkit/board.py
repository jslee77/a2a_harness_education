"""관제판: 업무일지를 결재 서류 모양으로 보여 주고, 사람이 승인할 수 있게 한다."""
import json
from dataclasses import asdict
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from team import lead, trace
from team.errors import AgentStop
from team.settings import load_harness, output_dir

HOST, PORT = "127.0.0.1", 8000
PAGE = Path(__file__).parent / "page"
OWN_ORIGINS = {f"http://{name}:{PORT}" for name in (HOST, "localhost")}
POLICY = "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
RECENT_JOBS = 20
STAGES = (("조사", "researcher"), ("작성", "writer"), ("검수", "reviewer"))
STOPPED = ("FAILED", "REJECTED", "CANCELED")


def _mark(events: list[dict], agent: str) -> str:
    """한 담당자의 결재 칸에 찍힐 글자."""
    mark = ""
    for event in events:
        if event["kind"] == "send" and event.get("to") == agent:
            mark = "진행"
        elif event["agent"] == agent and event["kind"] == "state" and event["state"] in STOPPED:
            mark = "중단"
        elif event["agent"] == agent and event["kind"] == "state" and event["state"] == "COMPLETED":
            mark = "완료"
        elif event["agent"] == agent and event["kind"] == "verdict":
            mark = "승인" if event["approved"] else "반려"
    return mark


def stamps(events: list[dict]) -> list[dict]:
    final = ""
    for event in events:
        if event["kind"] == "submit":
            final = "대기" if event["status"] == "결재 대기" else "생략"
        elif event["kind"] == "approve":
            final = "승인"
    rows = [{"name": name, "mark": _mark(events, agent)} for name, agent in STAGES]
    return [*rows, {"name": "결재", "mark": final}]


def _report(job: str) -> tuple[str, bool]:
    """(보고서 글, 결재 대기 여부)"""
    for folder, waiting in (("pending", True), ("reports", False)):
        path = output_dir() / folder / f"{job}.md"
        if path.exists():
            return path.read_text(encoding="utf-8"), waiting
    return "", False


def status(wanted: str | None) -> dict:
    jobs = list(dict.fromkeys(event["job"] for event in reversed(trace.read())))[:RECENT_JOBS]
    job = wanted if wanted in jobs else next(iter(jobs), None)
    events = trace.read(job) if job else []
    report, waiting = _report(job) if job else ("", False)
    try:
        harness, problem = asdict(load_harness()), ""
    except AgentStop as stop:
        harness, problem = None, str(stop)
    return {
        "job": job,
        "jobs": jobs,
        "events": events,
        "stamps": stamps(events),
        "tokens": trace.tokens_used(job) if job else 0,
        "report": report,
        "waiting": waiting,
        "harness": harness,
        "problem": problem,
    }


async def home(_request: Request) -> FileResponse:
    return FileResponse(PAGE / "index.html", headers={"Content-Security-Policy": POLICY, "X-Content-Type-Options": "nosniff"})


async def show_status(request: Request) -> JSONResponse:
    return JSONResponse(status(request.query_params.get("job")), headers={"Cache-Control": "no-store"})


async def approve(request: Request) -> JSONResponse:
    """관제판 화면에서 온 요청만 받는다. 다른 웹사이트가 몰래 승인하지 못하게 한다."""
    if request.headers.get("origin") not in OWN_ORIGINS:
        return JSONResponse({"error": "관제판 화면에서만 승인할 수 있습니다."}, status_code=403)
    try:
        job = (await request.json())["job"]
        if not isinstance(job, str):
            raise TypeError
        lead.approve(job)
    except (json.JSONDecodeError, KeyError, TypeError):
        return JSONResponse({"error": "업무 번호가 없습니다."}, status_code=400)
    except AgentStop as stop:
        return JSONResponse({"error": str(stop)}, status_code=400)
    return JSONResponse({"ok": True})


app = Starlette(
    routes=[
        Route("/", home),
        Route("/api/status", show_status),
        Route("/api/approve", approve, methods=["POST"]),
        Mount("/page", StaticFiles(directory=PAGE)),
    ],
    middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])],
)

if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
