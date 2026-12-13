"""녹화 모드: 실습서에 있는 장면만 보여 주고, 다른 질문에는 솔직하게 없다고 말한다."""
import pytest

from team import replay
from team.errors import AgentStop

SURVEY = "우리 회사 재택근무 설문 응답률이 몇 %인가요?"
LOCAL = [{"name": "list_docs"}, {"name": "read_doc"}]
MCP = [*LOCAL, {"name": "survey_summary"}]
GUIDE = "사실마다 [출처: 문서이름]을 붙입니다."


def ask(question):
    return [{"role": "user", "content": question}]


@pytest.mark.parametrize(
    "system,specs,name",
    [
        ("리서처입니다.", [], "researcher-survey-plain"),
        (GUIDE, [], "researcher-survey-guided"),
        (GUIDE, LOCAL, "researcher-survey-local"),
        (GUIDE, MCP, "researcher-survey-mcp"),
    ],
)
def test_each_stage_of_the_lab_has_its_own_scene(system, specs, name):
    assert replay.scene_name("researcher", "", system, ask(SURVEY), specs) == name


def test_writer_and_reviewer_use_the_scene_they_are_given():
    assert replay.scene_name("writer", "writer-revise", "", ask("무엇이든"), []) == "writer-revise"
    assert replay.scene_name("reviewer", "", "", ask("무엇이든"), MCP) == "reviewer"


def test_unknown_question_is_refused_not_answered_with_something_else():
    with pytest.raises(AgentStop, match="실습서"):
        replay.scene_name("researcher", "", GUIDE, ask("점심 메뉴 추천"), MCP)


def test_similar_but_different_question_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(replay, "RECORDINGS", tmp_path)
    answer = {"model": "m", "stop_reason": "end_turn", "content": [], "usage": {}}
    replay.save("researcher-survey-mcp", ask(SURVEY), answer)
    assert replay.load("researcher-survey-mcp", ask(SURVEY))[1] == "recorded"
    with pytest.raises(AgentStop, match="몇 %인가요"):
        replay.load("researcher-survey-mcp", ask("응답률이 왜 낮나요?"))


def test_blocked_and_unblocked_endings_are_kept_apart(tmp_path, monkeypatch):
    monkeypatch.setattr(replay, "RECORDINGS", tmp_path)

    def says(text):
        return {"model": "m", "stop_reason": "end_turn", "content": [{"type": "text", "text": text}], "usage": {}}

    def after(failed):
        result = {"type": "tool_result", "tool_use_id": "t", "content": "x", "is_error": failed}
        return [*ask("급여"), {"role": "assistant", "content": []}, {"role": "user", "content": [result]}]

    for failed, text in ((True, "막혔습니다"), (False, "열었습니다")):
        replay.save("researcher-salary-mcp", ask("급여"), says("찾는 중"))
        replay.save("researcher-salary-mcp", after(failed), says(text))
    assert replay.load("researcher-salary-mcp", after(False))[0]["content"][0]["text"] == "열었습니다"
    assert replay.load("researcher-salary-mcp", after(True))[0]["content"][0]["text"] == "막혔습니다"
