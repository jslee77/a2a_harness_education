"""환경 점검: 강의 시작 전에 막힐 만한 곳을 미리 찾는다. 과금되는 호출은 하지 않는다."""
import shutil
import sys

import anthropic

from labkit.office import AGENTS, BOARD_PORT, is_open
from labkit.result import Item
from team import docs
from team.llm import current_mode, current_model
from team.settings import load_harness, output_dir

ANSWER_WAIT = 15


def check_python() -> Item:
    version = ".".join(map(str, sys.version_info[:3]))
    return Item("파이썬", sys.version_info[:2] >= (3, 12), f"버전 {version}")


def check_files() -> Item:
    load_harness()
    return Item("실습 파일", len(docs.list_names()) >= 6, f"사내 문서 {len(docs.list_names())}개, 설정 파일 정상")


def check_korean() -> Item:
    path = output_dir() / "한글확인.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("가나다상사", encoding="utf-8")
    ok = path.read_text(encoding="utf-8") == "가나다상사"
    path.unlink()
    return Item("한글 저장", ok, "한글 이름과 내용이 깨지지 않습니다" if ok else "한글 파일을 저장하지 못했습니다")


def check_ports() -> Item:
    busy = [str(p) for p in (*(a.port for a in AGENTS.values()), BOARD_PORT) if is_open(p)]
    detail = f"사용 중: {', '.join(busy)}. 'lab up'이 켜진 창이 있으면 정상입니다" if busy else "팀원이 앉을 자리가 비어 있습니다"
    return Item("자리(포트)", not busy, detail)


def check_claude_code() -> Item:
    found = shutil.which("claude") is not None
    detail = "설치됨" if found else "없음. 프롬프트 대신 완성 코드를 붙여 넣는 길로 진행하면 됩니다"
    return Item("Claude Code (선택)", True, detail)


def check_model() -> Item:
    name = "모델 연결"
    if current_mode() == "replay":
        return Item(name, True, "녹화 모드입니다. 키 없이 저장된 응답으로 진행합니다")
    model = current_model()
    try:
        found = anthropic.Anthropic(timeout=ANSWER_WAIT, max_retries=1).models.retrieve(model)
    except anthropic.AuthenticationError:
        return Item(name, False, "키가 올바르지 않습니다. .env 파일의 키를 다시 붙여 넣으세요")
    except anthropic.NotFoundError:
        return Item(name, False, f"'{model}' 모델을 쓸 수 없습니다. .env 파일의 MODEL을 확인하세요")
    except anthropic.APIConnectionError:
        return Item(name, False, "인터넷에 연결되지 않았습니다. 회사 보안망이면 휴대폰 테더링을 써 보세요")
    except anthropic.APIStatusError as error:
        return Item(name, False, f"모델 서버가 거절했습니다 (코드 {error.status_code}). 강사에게 알려 주세요")
    except TypeError:
        return Item(name, False, "키가 없습니다. .env 파일의 ANTHROPIC_API_KEY= 뒤에 붙여 넣으세요")
    return Item(name, True, f"{found.display_name} 사용 가능")


def examine() -> list[Item]:
    return [check_python(), check_files(), check_korean(), check_ports(), check_claude_code(), check_model()]
