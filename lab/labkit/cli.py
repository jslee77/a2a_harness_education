"""실습 명령 모음.  사용법: uv run lab --help

team 폴더의 코드는 수강생이 고치는 곳이라 오타가 있을 수 있다. 그래서 여기서 미리 불러오지
않고, 명령을 실행할 때 불러와 문제가 있으면 위치를 설명한다.
"""
import argparse
import asyncio
import sys
import traceback
from datetime import datetime
from pathlib import Path

from labkit import show
from team.errors import AgentStop
from team.settings import ROOT, output_dir

REPORT_REQUEST = "재택근무를 주 2일에서 3일로 늘릴지 1장짜리 검토 보고서를 만들어 주세요."
SURVEY_QUESTION = "우리 회사 재택근무 설문 응답률이 몇 %인가요?"
AGENT_NAMES = ("researcher", "writer", "reviewer", "rule_reviewer")
LABS = ("1", "2", "3", "4", "5")


def new_job() -> str:
    return datetime.now().strftime("job-%m%d-%H%M%S")


def _report_failures(results) -> None:
    show.items(results)
    if not all(item.ok for item in results):
        sys.exit(1)


def doctor(_args) -> None:
    from labkit.doctor import examine

    _report_failures(examine())
    show.say("[bold]준비가 끝났습니다.[/]")


def ask(args) -> None:
    from team import researcher

    job = new_job()
    show.answer(job, asyncio.run(show.follow(job, researcher.work(args.question, job))))


def tools(_args) -> None:
    from team.toolbox import company_docs

    async def listing() -> list[dict]:
        async with company_docs() as box:
            return box.specs

    for spec in asyncio.run(listing()):
        show.say(f"[bold]{spec['name']}[/]  {spec['description']}")


def up(_args) -> None:
    from labkit import office

    def ready() -> None:
        show.say(f"[bold green]팀이 모두 켜졌습니다.[/] 관제판: http://127.0.0.1:{office.BOARD_PORT}")
        for name, agent in office.AGENTS.items():
            show.say(f"  {name:<14} 명함: http://127.0.0.1:{agent.port}/{office.CARD_PATH}")
        show.say("이 창은 그대로 두고 새 창에서 명령을 실행하세요. 끄려면 Ctrl+C")

    def problem(text: str) -> None:
        show.say(f"[bold red]멈춤[/]  {show.escape(text)}\n코드를 고쳐 저장하면 다시 켭니다.")

    office.run_and_reload(ready, problem)


def _wait_for_team() -> None:
    from labkit import office

    office.wait_for_latest_code(show.say)


def send(args) -> None:
    from team import a2a_client

    _wait_for_team()
    job = new_job()
    show.answer(job, asyncio.run(show.follow(job, a2a_client.ask(args.agent, args.text, job))))


def _make_report(request: str):
    from team import lead

    job = new_job()
    show.say(f"업무를 시작합니다: {job}")
    result = asyncio.run(show.follow(job, lead.make_report(request, job)))
    show.outcome(result)
    return result


def run(args) -> None:
    _wait_for_team()
    _make_report(args.request)


def demo(args) -> None:
    from labkit.office import team_running

    with team_running():
        _make_report(args.request)


def approve(args) -> None:
    from team import lead

    show.say(f"승인했습니다: {lead.approve(args.job)}")


def evaluate(_args) -> None:
    from labkit import score

    _wait_for_team()
    results = score.grade(_make_report(REPORT_REQUEST))
    show.scores(results, score.previous())
    score.remember(results)


def check(args) -> None:
    from labkit.check import examine

    _report_failures(asyncio.run(examine(int(args.lab))))
    show.say(f"[bold]실습 {args.lab} 통과![/]")


def goto(args) -> None:
    from labkit import steps

    backup = steps.goto(steps.DONE if args.lab == "done" else int(args.lab))
    name = "완성 상태" if args.lab == "done" else f"실습 {args.lab}의 시작 상태"
    show.say(f"{name}로 바꿨습니다. 조금 전까지의 내 작업은 여기에 있습니다: {backup}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lab", description="보고서 팀 실습 명령")
    commands = parser.add_subparsers(required=True, metavar="명령")

    def add(name, work, text):
        command = commands.add_parser(name, help=text)
        command.set_defaults(work=work)
        return command

    add("doctor", doctor, "환경 점검 (과금 없음)")
    add("ask", ask, "리서처에게 바로 묻기").add_argument("question", nargs="?", default=SURVEY_QUESTION)
    add("tools", tools, "문서 서버가 내놓은 도구 보기")
    add("up", up, "팀원과 관제판 모두 켜기")
    sending = add("send", send, "팀원 한 명에게 협조전 보내기")
    sending.add_argument("agent", choices=AGENT_NAMES)
    sending.add_argument("text", nargs="?", default=SURVEY_QUESTION)
    add("run", run, "켜져 있는 팀에게 보고서 맡기기").add_argument("request", nargs="?", default=REPORT_REQUEST)
    add("demo", demo, "팀을 켜고, 보고서를 만들고, 끄기").add_argument("request", nargs="?", default=REPORT_REQUEST)
    add("approve", approve, "결재 대기 중인 보고서 승인").add_argument("job")
    add("eval", evaluate, "보고서를 만들고 안전장치 점수 매기기")
    add("check", check, "실습 단계 점검 (과금 없음)").add_argument("lab", choices=LABS)
    add("goto", goto, "실습 단계로 건너뛰기").add_argument("lab", choices=(*LABS, "done"))
    return parser


def _where(error: BaseException) -> str:
    """수강생이 고치는 폴더에서 문제가 난 마지막 위치."""
    frames = [f for f in traceback.extract_tb(error.__traceback__) if Path(f.filename).is_relative_to(ROOT / "team")]
    return f"team/{Path(frames[-1].filename).name} {frames[-1].lineno}번째 줄: " if frames else ""


def _explain(error: Exception) -> str:
    if isinstance(error, AgentStop):
        return str(error)
    log = output_dir() / "logs" / "error.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    log.write_text("".join(traceback.format_exception(error)), encoding="utf-8")
    if isinstance(error, SyntaxError):
        place = f"{Path(error.filename or '').name} {error.lineno}번째 줄에 오타가 있습니다: {(error.text or '').strip()}"
    else:
        place = f"{_where(error)}{type(error).__name__}: {error}"
    return f"{place}\n고치기 어려우면 'uv run lab goto 단계번호'로 되돌리세요. 자세한 기록: {log}"


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    args = _parser().parse_args()
    try:
        args.work(args)
    except KeyboardInterrupt:
        show.say("종료합니다.")
    except Exception as error:  # 어떤 오류든 긴 영어 대신 짧은 설명을 보여 준다
        show.say(f"[bold red]멈춤[/]  {show.escape(_explain(error))}")
        sys.exit(1)


if __name__ == "__main__":
    main()
