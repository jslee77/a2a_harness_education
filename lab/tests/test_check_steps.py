"""점검과 단계 이동을 같은 프로그램 안에서 확인한다(화면 흐름은 test_steps.py가 본다)."""
import shutil

import pytest

from labkit import check, steps
from team import lead, researcher
from team.errors import AgentStop
from team.llm import Reply
from team.settings import ROOT
from team.toolbox import LocalTools

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("number", sorted(check.CHECKS))
async def test_finished_project_passes_every_check(number):
    assert all(item.ok for item in await check.examine(number)), await check.examine(number)


async def test_common_mistakes_get_a_specific_hint(monkeypatch):
    async def forgets_the_memo(request, job):
        await lead.ask("researcher", request, job)
        await lead.ask("writer", request, job)

    monkeypatch.setattr(lead, "make_report", forgets_the_memo)
    assert "순서" in (await check.examine(4))[0].detail

    async def crashes(_task, _job):
        raise ValueError("이름을 잘못 씀")

    monkeypatch.setattr(researcher, "work", crashes)
    assert "ValueError" in (await check.examine(2))[1].detail


async def test_local_tools_read_documents_and_explain_mistakes():
    tools = LocalTools()
    assert "survey.csv" in (await tools.call("list_docs", {}))[0]
    assert (await tools.call("read_doc", {"name": "hr-policy.md"}))[1] is False
    assert (await tools.call("read_doc", {"name": "../.env"}))[1] is True


def test_goto_rewrites_only_lab_files_and_keeps_a_backup(tmp_path, monkeypatch):
    for path in {*steps.STITCHES.values(), *steps.RESET_ONLY}:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / path, tmp_path / path)
    monkeypatch.setattr(steps, "ROOT", tmp_path)
    backup = steps.goto(4)
    lead_now = (tmp_path / "team/lead.py").read_text(encoding="utf-8")
    assert "실습 4-2: 세 사람에게" in lead_now and "▼ 실습 5-2" in lead_now
    assert (backup / "team/lead.py").read_text(encoding="utf-8") == (ROOT / "team/lead.py").read_text(encoding="utf-8")
    steps.goto(steps.DONE)
    assert (tmp_path / "team/lead.py").read_text(encoding="utf-8") == (ROOT / "team/lead.py").read_text(encoding="utf-8")


def test_missing_marker_is_reported(tmp_path, monkeypatch):
    (tmp_path / "team").mkdir()
    (tmp_path / "team/loop.py").write_text("표시가 없는 파일", encoding="utf-8")
    monkeypatch.setattr(steps, "ANSWERS", tmp_path)
    with pytest.raises(AgentStop, match="1-3"):
        steps.answer_of("1-3")


def test_reply_text_ignores_hidden_thinking():
    reply = Reply("end_turn", [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": "답"}], 0, "live")
    assert reply.text == "답" and reply.tool_calls == []
