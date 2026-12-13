"""사내 문서 MCP 서버: 어떤 AI 앱이든 꽂아 쓸 수 있는 도구 모음."""
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from team import docs

server = MCPServer("사내 문서 서버")


@server.tool()
def list_docs() -> str:
    """사내 문서의 이름을 모두 보여 준다. 문서를 읽기 전에 먼저 쓴다."""
    return "\n".join(docs.list_names())


@server.tool()
def read_doc(name: str) -> str:
    """문서 하나를 통째로 읽는다. name은 list_docs가 알려 준 이름이다."""
    try:
        return f"[문서: {name}]\n{docs.read(name)}"
    except docs.DocNotFound as error:
        raise ToolError(str(error)) from None


# ▼ 실습 2-2
@server.tool()
def survey_summary() -> str:
    """설문 원본을 직접 세어 응답률과 희망 일수를 정확히 계산한다."""
    rows = docs.read_table("survey.csv")
    answered = [row for row in rows if row["응답여부"] == "Y"]
    rate = len(answered) / len(rows) * 100
    more = sum(int(row["희망_재택일수"]) >= 3 for row in answered)
    return f"전체 {len(rows)}명, 응답 {len(answered)}명, 응답률 {rate:.1f}%, 주 3일 이상 희망 {more}명 [출처: survey.csv]"
# ▲


if __name__ == "__main__":
    server.run()
