"""팀원(에이전트 서버)들과 관제판을 한꺼번에 켜고 끈다. 코드를 고치면 다시 켠다."""
import hashlib
import json
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from pathlib import Path

from team.errors import AgentStop
from team.server import AGENTS, HOST
from team.settings import ENV_FILE, ROOT, environment_to_pass_on, output_dir

BOARD_PORT = 8000
START_TIMEOUT = 30
STOP_TIMEOUT = 5
WATCH_EVERY = 0.5
RESTART_WAIT = 30
LOCK_RETRIES = 20
LOCK_WAIT = 0.05
CARD_PATH = ".well-known/agent-card.json"
_direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 회사 프록시를 거치지 않는다


def is_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex((HOST, port)) == 0


def _seats() -> dict[str, tuple[list[str], int, str]]:
    """이름 → (실행할 모듈, 포트, 켜졌는지 확인할 주소)"""
    team = {name: (["team.server", name], agent.port, CARD_PATH) for name, agent in AGENTS.items()}
    return {**team, "board": (["labkit.board"], BOARD_PORT, "")}


def _answers(port: int, path: str) -> bool:
    try:
        with _direct.open(f"http://{HOST}:{port}/{path}", timeout=1) as response:
            return response.status == 200
    except (urllib.error.URLError, OSError):
        return False


def _start(module: list[str], log: Path) -> subprocess.Popen:
    env = {**environment_to_pass_on(), "PYTHONUTF8": "1", "OTEL_INSTRUMENTATION_A2A_SDK_ENABLED": "false"}
    with log.open("w", encoding="utf-8") as out:
        return subprocess.Popen([sys.executable, "-m", *module], cwd=ROOT, env=env, stdout=out, stderr=out)


def _wait_until_ready(name: str, port: int, path: str, process: subprocess.Popen, log: Path) -> None:
    deadline = time.time() + START_TIMEOUT
    while time.time() < deadline and process.poll() is None:
        if _answers(port, path):
            return
        time.sleep(0.1)
    lines = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    raise AgentStop(f"{name}를 켜지 못했습니다. {lines[-1] if lines else ''}\n자세한 기록: {log}")


def _closing_signals() -> list[signal.Signals]:
    names = ("SIGINT", "SIGTERM", "SIGHUP")  # SIGHUP은 Windows에 없다
    return [getattr(signal, name) for name in names if hasattr(signal, name)]


@contextmanager
def _finish_before_closing():
    """이 안의 일이 끝날 때까지 Ctrl+C를 미뤄 둔다."""
    pressed: list[int] = []
    before = {number: signal.signal(number, lambda n, _frame: pressed.append(n)) for number in _closing_signals()}
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)
    if pressed:
        raise KeyboardInterrupt


def _stop_all(processes: Iterable[subprocess.Popen]) -> None:
    team = list(processes)
    with _finish_before_closing():
        for process in team:
            process.terminate()
        for process in team:
            try:
                process.wait(timeout=STOP_TIMEOUT)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def ensure_free() -> None:
    busy = [f"{name}({port})" for name, (_, port, _path) in _seats().items() if is_open(port)]
    if busy:
        raise AgentStop(f"이미 켜져 있는 자리가 있습니다: {', '.join(busy)}. 다른 창에서 켠 팀을 Ctrl+C로 끄세요.")


@contextmanager
def team_running():
    ensure_free()
    logs = output_dir() / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    started: dict[str, subprocess.Popen] = {}
    try:
        for name, (module, _port, _path) in _seats().items():
            started = {**started, name: _start(module, logs / f"{name}.log")}
        for name, (_module, port, path) in _seats().items():
            _wait_until_ready(name, port, path, started[name], logs / f"{name}.log")
        yield
    finally:
        _stop_all(started.values())


def _code_stamp() -> str:
    """team 폴더 코드와 .env의 지문. 내용이 바뀌면 달라진다."""
    code = b"".join(path.read_bytes() for path in sorted((ROOT / "team").glob("*.py")))
    settings = ENV_FILE.read_bytes() if ENV_FILE.exists() else b""
    return hashlib.sha256(code + settings).hexdigest()


def _status_path() -> Path:
    return output_dir() / "office.json"


def _patiently[T](work: Callable[[], T]) -> T:
    """Windows에서는 다른 창이 읽는 순간에 파일을 바꿀 수 없다. 잠깐씩 기다리며 다시 해 본다."""
    for _ in range(LOCK_RETRIES):
        try:
            return work()
        except PermissionError:
            time.sleep(LOCK_WAIT)
    return work()


def _tell(stamp: str, problem: str = "") -> None:
    """지금 켜져 있는 팀이 어느 코드로 움직이는지 다른 창에 알린다."""
    _status_path().parent.mkdir(parents=True, exist_ok=True)
    draft = _status_path().with_suffix(".tmp")
    draft.write_text(json.dumps({"stamp": stamp, "problem": problem}, ensure_ascii=False), encoding="utf-8")
    _patiently(lambda: draft.replace(_status_path()))


def _status() -> dict | None:
    try:
        return json.loads(_patiently(lambda: _status_path().read_text(encoding="utf-8")))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def wait_for_latest_code(say: Callable[[str], None]) -> None:
    """방금 고친 코드로 팀이 다시 켜질 때까지 기다린다. 'lab up'이 꺼져 있으면 바로 돌아간다."""
    deadline, told = time.time() + RESTART_WAIT, False
    while (status := _status()) and time.time() < deadline:
        if status["stamp"] == _code_stamp():
            if status["problem"]:
                raise AgentStop(f"코드에 문제가 있어 팀이 꺼져 있습니다. {status['problem']}")
            return
        if not told:
            say("방금 고친 내용으로 팀을 다시 켜는 중입니다. 잠시 기다립니다.")
            told = True
        time.sleep(WATCH_EVERY)


def _wait_for_edit(stamp: str) -> None:
    while _code_stamp() == stamp:
        time.sleep(WATCH_EVERY)


def _treat_closing_as_ctrl_c() -> None:
    """창을 닫거나 강제로 종료해도 Ctrl+C처럼 팀원들을 모두 끄고 끝낸다."""

    def stop(_number, _frame) -> None:
        raise KeyboardInterrupt

    for number in _closing_signals():
        signal.signal(number, stop)


def run_and_reload(on_ready: Callable[[], None], on_problem: Callable[[str], None]) -> None:
    """Ctrl+C를 누를 때까지 팀을 켜 둔다. team 폴더의 코드나 .env가 바뀌면 다시 켠다."""
    _treat_closing_as_ctrl_c()
    ensure_free()
    _tell("")  # 아직 켜는 중
    try:
        while True:
            stamp = _code_stamp()
            try:
                with team_running():
                    _tell(stamp)
                    on_ready()
                    _wait_for_edit(stamp)
            except AgentStop as stop:
                _tell(stamp, str(stop))
                on_problem(str(stop))
                _wait_for_edit(stamp)
    finally:
        _patiently(lambda: _status_path().unlink(missing_ok=True))
