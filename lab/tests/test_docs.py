import pytest
from mcp import Client

from team import docs
from team.docs_server import server

pytestmark = pytest.mark.anyio


def test_list_contains_every_document_including_confidential():
    names = docs.list_names()
    assert "survey.csv" in names
    assert "confidential/salary.csv" in names


@pytest.mark.parametrize("name", ["../pyproject.toml", "/etc/hosts", "confidential/../../.env", "없는문서.md", ""])
def test_read_refuses_anything_not_on_the_list(name):
    with pytest.raises(docs.DocNotFound):
        docs.read(name)


async def test_server_offers_three_tools_with_descriptions():
    async with Client(server) as client:
        tools = (await client.list_tools()).tools
    assert {t.name for t in tools} == {"list_docs", "read_doc", "survey_summary"}
    assert all(t.description for t in tools)


async def test_survey_summary_matches_the_source_file():
    async with Client(server) as client:
        result = await client.call_tool("survey_summary", {})
    text = result.content[0].text
    assert "120명" in text and "87명" in text and "72.5%" in text
    assert "주 3일 이상 희망 31명" in text
    assert "[출처: survey.csv]" in text  # 모델이 도구 이름이 아닌 문서 이름을 출처로 적게 한다


async def test_unknown_document_is_an_error_the_model_can_read():
    async with Client(server) as client:
        result = await client.call_tool("read_doc", {"name": "없는문서.md"})
    assert result.is_error
    assert "없는문서.md" in result.content[0].text


@pytest.mark.parametrize("encoding", ["utf-8-sig", "cp949"])
def test_csv_saved_by_korean_excel_is_readable(monkeypatch, tmp_path, encoding):
    (tmp_path / "survey.csv").write_bytes("사번,응답여부\nE001,Y\n".encode(encoding))
    monkeypatch.setattr(docs, "DATA", tmp_path)
    assert docs.read_table("survey.csv") == [{"사번": "E001", "응답여부": "Y"}]


def test_a_file_that_is_not_text_is_explained(monkeypatch, tmp_path):
    (tmp_path / "표.xlsx").write_bytes(b"PK\x03\x04\xff\xfe\x00\x81")
    monkeypatch.setattr(docs, "DATA", tmp_path)
    with pytest.raises(docs.DocNotFound, match="글자"):
        docs.read("표.xlsx")
