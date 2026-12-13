"""harness.toml(안전장치)과 team.toml(주소록)을 읽는다."""
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

from team.errors import AgentStop

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"


def _load_env_file() -> dict[str, str]:
    """.env의 값을 환경 변수에 넣는다. 터미널에서 직접 정한 값이 있으면 그것을 따른다."""
    values = {k: v for k, v in dotenv_values(ENV_FILE).items() if v is not None and k not in os.environ}
    os.environ.update(values)
    return values


FROM_FILE = _load_env_file()


def environment_to_pass_on() -> dict[str, str]:
    """새로 켜는 팀원에게 물려줄 환경 변수. .env에서 온 값은 빼서, 팀원이 지금의 .env를 다시 읽게 한다."""
    return {k: v for k, v in os.environ.items() if FROM_FILE.get(k) != v}


@dataclass(frozen=True)
class Harness:
    max_turns: int
    max_revisions: int
    budget_on: bool
    max_tokens: int
    permission_on: bool
    deny: tuple[str, ...]
    approval_on: bool


def home() -> Path:
    """설정과 결과물이 놓이는 폴더. 테스트에서는 임시 폴더로 바꾼다."""
    return Path(os.environ.get("LAB_HOME") or ROOT)


def output_dir() -> Path:
    return home() / "output"


def _read_toml(name: str) -> dict:
    try:
        return tomllib.loads((home() / name).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise AgentStop(f"{name} 파일이 없습니다.") from None
    except tomllib.TOMLDecodeError as error:
        raise AgentStop(f"{name} 파일에 오타가 있습니다: {error}") from None


def _number(data: dict, key: str, least: int) -> int:
    value = data.get(key)
    if type(value) is not int or value < least:
        raise AgentStop(f"harness.toml의 {key} 값은 {least} 이상의 숫자여야 합니다.")
    return value


def _switch(data: dict, key: str) -> bool:
    value = data.get(key)
    if type(value) is not bool:
        raise AgentStop(f"harness.toml의 {key} 값은 true 또는 false여야 합니다.")
    return value


def _patterns(data: dict, key: str) -> tuple[str, ...]:
    value = data.get(key)
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise AgentStop(f'harness.toml의 {key} 값은 ["폴더/*"] 같은 목록이어야 합니다.')
    return tuple(value)


def load_harness() -> Harness:
    data = _read_toml("harness.toml")
    return Harness(
        max_turns=_number(data, "max_turns", 1),
        max_revisions=_number(data, "max_revisions", 0),
        budget_on=_switch(data, "budget_on"),
        max_tokens=_number(data, "max_tokens", 1),
        permission_on=_switch(data, "permission_on"),
        deny=_patterns(data, "deny"),
        approval_on=_switch(data, "approval_on"),
    )


def address_of(agent: str) -> str:
    address = _read_toml("team.toml").get("address", {}).get(agent)
    if not isinstance(address, str) or not address.startswith("http"):
        raise AgentStop(f"team.toml에 {agent}의 주소가 없습니다.")
    return address
