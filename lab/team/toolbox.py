"""에이전트가 쓰는 도구 상자. MCP 서버의 도구를 모델이 읽는 모양으로 바꿔 준다."""
import sys
from contextlib import asynccontextmanager
from typing import Protocol

from mcp import Client, StdioServerParameters

from team import docs
from team.errors import AgentStop
from team.settings import ROOT

TOOL_TIMEOUT = 30


class Toolbox(Protocol):
    specs: list[dict]

    async def call(self, name: str, args: dict) -> tuple[str, bool]:
        """(결과 글, 실패 여부)를 돌려준다."""


class NoTools:
    specs: list[dict] = []

    async def call(self, name: str, args: dict) -> tuple[str, bool]:
        return f"'{name}' 도구가 없습니다.", True


class LocalTools:
    """이 프로그램 안에서만 쓸 수 있는 도구. 다른 AI 앱은 쓰지 못한다."""

    specs = [
        {"name": "list_docs", "description": "사내 문서의 이름을 모두 보여 준다.", "input_schema": {"type": "object", "properties": {}}},
        {
            "name": "read_doc",
            "description": "문서 하나를 통째로 읽는다.",
            "input_schema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
        },
    ]

    async def call(self, name: str, args: dict) -> tuple[str, bool]:
        if name == "list_docs":
            return "\n".join(docs.list_names()), False
        try:
            return docs.read(args.get("name", "")), False
        except docs.DocNotFound as error:
            return str(error), True


class McpTools:
    def __init__(self, client: Client, specs: list[dict]):
        self._client = client
        self.specs = specs

    async def call(self, name: str, args: dict) -> tuple[str, bool]:
        result = await self._client.call_tool(name, args)
        text = "\n".join(part.text for part in result.content if part.type == "text")
        return text, bool(result.is_error)


@asynccontextmanager
async def company_docs():
    """사내 문서 MCP 서버를 켜고 연결한다. 다 쓰면 저절로 꺼진다."""
    command = StdioServerParameters(
        command=sys.executable,
        args=["-m", "team.docs_server"],
        cwd=str(ROOT),
        env={"PYTHONUTF8": "1", "PYTHONPATH": str(ROOT)},
    )
    try:
        async with Client(command, read_timeout_seconds=TOOL_TIMEOUT) as client:
            tools = (await client.list_tools()).tools
            specs = [{"name": t.name, "description": t.description or "", "input_schema": t.input_schema} for t in tools]
            yield McpTools(client, specs)
    except BaseExceptionGroup as group:
        raise _reason_inside(group) or group from None


def _reason_inside(error: BaseException) -> AgentStop | None:
    """MCP 연결이 여러 겹으로 싼 오류에서 '멈춘 이유'를 꺼낸다."""
    if isinstance(error, AgentStop):
        return error
    inner = error.exceptions if isinstance(error, BaseExceptionGroup) else ()
    return next((found for e in inner if (found := _reason_inside(e))), None)
