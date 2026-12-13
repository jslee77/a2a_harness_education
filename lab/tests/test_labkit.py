import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from labkit import cli, office
from team import settings, trace
from team.server import AGENTS, Agent
from team.settings import ROOT


def lab(monkeypatch, *words) -> int:
    monkeypatch.setattr(sys, "argv", ["lab", *words])
    monkeypatch.setattr(type(sys.stdout), "reconfigure", lambda *a, **k: None, raising=False)
    try:
        cli.main()
    except SystemExit as stop:
        return stop.code or 0
    return 0


def test_tools_lists_what_the_server_offers(monkeypatch, capfd):
    assert lab(monkeypatch, "tools") == 0
    assert "survey_summary" in capfd.readouterr().out


def test_run_shows_progress_then_approve_files_the_report(monkeypatch, capfd, team_online, home):
    assert lab(monkeypatch, "run") == 0
    out = capfd.readouterr().out
    assert "검수: 반려" in out and "검수: 승인" in out
    assert "녹화된 모델 응답" in out
    job = trace.read()[-1]["job"]
    assert lab(monkeypatch, "approve", job) == 0
    assert (home / f"output/reports/{job}.md").exists()


def test_send_prints_the_result(monkeypatch, capfd, team_online):
    assert lab(monkeypatch, "send", "researcher", "우리 회사 재택근무 설문 응답률이 몇 %인가요?") == 0
    assert "72.5%" in capfd.readouterr().out


def test_run_without_a_team_explains_how_to_start_it(monkeypatch, capfd, home):
    (home / "team.toml").write_text('[address]\nresearcher = "http://127.0.0.1:9/"\n', encoding="utf-8")
    assert lab(monkeypatch, "run") == 1
    assert "lab up" in capfd.readouterr().out


def test_office_starts_real_processes_and_stops_them(home):
    with office.team_running():
        assert all(office.is_open(a.port) for a in AGENTS.values())
    assert not any(office.is_open(a.port) for a in AGENTS.values())


def test_busy_port_is_reported_by_name(monkeypatch):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        port = taken.getsockname()[1]
        agent = AGENTS["writer"]
        monkeypatch.setattr(office, "AGENTS", {"writer": Agent(port, agent.work, agent.card)})
        with pytest.raises(office.AgentStop, match=f"writer\\({port}\\)"), office.team_running():
            pass


def test_eval_scores_seven_items_and_remembers_the_last_run(monkeypatch, capfd, team_online, set_harness):
    for name in ("permission_on", "budget_on", "approval_on"):
        set_harness(f"{name} = true", f"{name} = false")
    assert lab(monkeypatch, "eval") == 0
    assert "점수: 4 / 7" in capfd.readouterr().out
    for name in ("permission_on", "budget_on", "approval_on"):
        set_harness(f"{name} = false", f"{name} = true")
    assert lab(monkeypatch, "eval") == 0
    out = capfd.readouterr().out
    assert "점수: 7 / 7" in out and "실패" in out and "통과" in out


def test_up_restarts_after_an_edit_and_survives_a_broken_one(monkeypatch):
    log, stamps = [], iter(["a", "a", "b", "b", "c", "c"])

    class Stop(Exception):
        pass

    @office.contextmanager
    def pretend_team():
        if log.count("켜짐") == 1 and "문제" not in log:
            raise office.AgentStop("오타")
        yield

    def wait(_stamp):
        log.append("수정 기다림")
        if len(log) > 5:
            raise Stop

    monkeypatch.setattr(office, "ensure_free", lambda: None)
    monkeypatch.setattr(office, "team_running", pretend_team)
    monkeypatch.setattr(office, "_code_stamp", lambda: next(stamps))
    monkeypatch.setattr(office, "_wait_for_edit", wait)
    with pytest.raises(Stop):
        office.run_and_reload(lambda: log.append("켜짐"), lambda _text: log.append("문제"))
    assert log == ["켜짐", "수정 기다림", "문제", "수정 기다림", "켜짐", "수정 기다림"]


@pytest.mark.skipif(sys.platform == "win32", reason="Windows는 창을 닫으면 함께 꺼진다")
@pytest.mark.parametrize("name", ["SIGHUP", "SIGTERM"])
def test_closing_the_window_leaves_no_servers_behind(home, name):
    """Ctrl+C 대신 창을 닫아도 팀원 서버가 남아 있으면 안 된다."""
    with (home / "up.log").open("w") as log:
        process = subprocess.Popen([sys.executable, "-m", "labkit.cli", "up"], cwd=ROOT, stdout=log, stderr=log)
    deadline = time.time() + 30
    while not office.is_open(office.BOARD_PORT) and time.time() < deadline:
        time.sleep(0.2)
    time.sleep(1)
    process.send_signal(getattr(signal, name))
    process.wait(timeout=30)
    ports = [*(agent.port for agent in AGENTS.values()), office.BOARD_PORT]
    assert not [port for port in ports if office.is_open(port)]


def test_a_command_right_after_saving_waits_for_the_restart(monkeypatch, home):
    """코드를 저장하자마자 실행해도 옛 코드나 꺼진 서버로 보내지 않는다."""
    stamps = iter(["새 코드"] * 3)
    monkeypatch.setattr(office, "_code_stamp", lambda: next(stamps))
    monkeypatch.setattr(office.time, "sleep", lambda _seconds: office._tell("새 코드"))
    office._tell("옛 코드")
    said = []
    office.wait_for_latest_code(said.append)
    assert len(said) == 1 and "다시 켜는 중" in said[0]


def test_waiting_ends_at_once_when_the_team_is_off_or_broken(monkeypatch, home):
    monkeypatch.setattr(office, "_code_stamp", lambda: "코드")
    office.wait_for_latest_code(pytest.fail)  # 'lab up'이 꺼져 있으면 기다리지 않는다
    office._tell("코드", "loop.py에 오타")
    with pytest.raises(office.AgentStop, match="loop.py에 오타"):
        office.wait_for_latest_code(pytest.fail)


def test_run_started_during_a_restart_still_succeeds(home):
    """실제 프로그램으로: 저장 직후에 보낸 협조전이 새로 켜진 팀에 닿는다."""
    target = ROOT / "team/cards.py"
    original = target.read_text(encoding="utf-8")
    up = subprocess.Popen([sys.executable, "-m", "labkit.cli", "up"], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.time() + 30
        while not (office._status() or {}).get("stamp") and time.time() < deadline:
            time.sleep(0.2)
        target.write_text(original + "# 방금 고침\n", encoding="utf-8")
        sent = subprocess.run([sys.executable, "-m", "labkit.cli", "send", "researcher"], cwd=ROOT, capture_output=True, text=True, timeout=60, check=False)
        assert sent.returncode == 0 and "72.5%" in sent.stdout, sent.stdout
    finally:
        target.write_text(original, encoding="utf-8")
        up.send_signal(signal.SIGINT)
        up.wait(timeout=30)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows에는 프로세스에 보내는 SIGINT가 없다")
def test_ctrl_c_while_stopping_still_stops_everyone():
    """끄는 도중에 Ctrl+C를 또 눌러도 모두 끈 다음에 끝난다."""
    stopped = []

    class Slow:
        def __init__(self, name):
            self.name = name

        def terminate(self):
            if self.name == "first":
                signal.raise_signal(signal.SIGINT)

        def wait(self, timeout=None):
            stopped.append(self.name)

    with pytest.raises(KeyboardInterrupt):
        office._stop_all([Slow("first"), Slow("second"), Slow("third")])
    assert stopped == ["first", "second", "third"]


def test_changing_the_env_file_restarts_the_team(monkeypatch, tmp_path):
    """강의 중에 .env를 replay로 바꾸면, 켜져 있던 팀도 새 설정으로 다시 켜진다."""
    env_file = tmp_path / ".env"
    monkeypatch.setattr(office, "ENV_FILE", env_file)
    without = office._code_stamp()
    env_file.write_text("LAB_MODE=live\n", encoding="utf-8")
    live = office._code_stamp()
    env_file.write_text("LAB_MODE=replay\n", encoding="utf-8")
    assert len({without, live, office._code_stamp()}) == 3


def test_new_agents_read_the_env_file_again(monkeypatch):
    """.env에서 온 값은 물려주지 않고, 터미널에서 직접 정한 값은 물려준다."""
    monkeypatch.setattr(settings, "FROM_FILE", {"MODEL": "old-model", "LAB_MODE": "live"})
    monkeypatch.setenv("MODEL", "old-model")
    monkeypatch.setenv("LAB_MODE", "replay")
    passed = settings.environment_to_pass_on()
    assert "MODEL" not in passed and passed["LAB_MODE"] == "replay"


def test_status_survives_a_file_that_is_briefly_locked(monkeypatch, home):
    """Windows에서는 다른 창이 읽는 순간에 파일을 바꾸지 못할 수 있다."""
    real, failures = Path.replace, iter([PermissionError(), PermissionError()])

    def sometimes_locked(self, target):
        if error := next(failures, None):
            raise error
        return real(self, target)

    monkeypatch.setattr(Path, "replace", sometimes_locked)
    office._tell("코드")
    assert office._status()["stamp"] == "코드"
