"""테스트 공통 준비: 임시 작업 폴더를 쓰고, 항상 녹화 모드로 돈다(과금 없음)."""
import shutil
import socket
import threading
import time
from contextlib import ExitStack, contextmanager

import pytest
import uvicorn

from team.server import AGENTS, build_app
from team.settings import ROOT

START_TIMEOUT = 10


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    for name in ("harness.toml", "team.toml"):
        shutil.copy(ROOT / name, tmp_path / name)
    monkeypatch.setenv("LAB_HOME", str(tmp_path))
    monkeypatch.setenv("LAB_MODE", "replay")
    return tmp_path


@pytest.fixture
def set_harness(home):
    def change(old: str, new: str) -> None:
        path = home / "harness.toml"
        text = path.read_text(encoding="utf-8")
        assert old in text, f"harness.toml에 없는 문구: {old}"
        path.write_text(text.replace(old, new), encoding="utf-8")

    return change


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def serving(app, port):
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + START_TIMEOUT
    while not server.started and time.time() < deadline:
        time.sleep(0.02)
    assert server.started, "테스트 서버가 켜지지 않았습니다"
    try:
        yield
    finally:
        server.should_exit = True
        thread.join(timeout=5)


@pytest.fixture
def team_online(home):
    """네 에이전트를 빈 포트에 켜고 team.toml을 그 주소로 바꾼다."""
    ports = {name: free_port() for name in AGENTS}
    lines = [f'{name} = "http://127.0.0.1:{port}/"' for name, port in ports.items()]
    (home / "team.toml").write_text("[address]\n" + "\n".join(lines), encoding="utf-8")
    with ExitStack() as stack:
        for name, port in ports.items():
            stack.enter_context(serving(build_app(name, port), port))
        yield ports
