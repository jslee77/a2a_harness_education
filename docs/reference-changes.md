# 레퍼런스 강의 이후 바뀐 내용 (강사용)

레퍼런스는 2025년 6~9월 기준이다. 개념 설명은 지금도 유효하지만 **코드와 규격 화면은 그대로 쓸 수 없다.** 수강생이 옛 자료나 검색 결과를 들고 질문할 때 이 표로 답한다. (2026-12-12 확인)

## 버전

| 항목 | 레퍼런스 | 이 강의 |
|---|---|---|
| A2A 규격 | 0.2.5 ~ 0.3 | 1.0 (최신 1.0.1) |
| `a2a-sdk` | 0.2.11 ~ 0.3 | 1.4.1 |
| MCP 규격 | 2025-06-18 | 2026-07-28 |
| `mcp` SDK | FastMCP 2.x | 2.3.0 |

## A2A 0.3 → 1.0

| 무엇 | 예전 | 지금 |
|---|---|---|
| 메시지 보내기 | `message/send`, `message/stream` | `SendMessage`, `SendStreamingMessage` |
| 업무 조회 | `tasks/get` | `GetTask`, 목록은 `ListTasks` |
| 명함 주소 | `/.well-known/agent.json` (0.2) | `/.well-known/agent-card.json` |
| 명함 속 접속 정보 | `url`, `preferredTransport` | `supportedInterfaces[]` |
| 내용물 | TextPart, FilePart, DataPart | `Part` 하나 (text, raw, url, data) |
| 상태 이름 | `completed`, `working` | `TASK_STATE_COMPLETED`, `TASK_STATE_WORKING` |
| 종류 표시 `kind`, 끝 표시 `final` | 있음 | 없어짐 |
| Python 타입 | Pydantic | Protobuf (`HasField`로 확인) |

서버 코드에서 가장 자주 나는 실수: 진행 상태를 보내기 전에 **Task를 먼저** 보내야 한다 (`lab/team/executor.py` 참고).

출처: [A2A 1.0의 변경점](https://a2a-protocol.org/latest/whats-new-v1/), [A2A 규격](https://a2a-protocol.org/latest/specification/), [a2a-python](https://github.com/a2aproject/a2a-python)

## MCP 2025-06-18 → 2026-07-28

| 무엇 | 예전 | 지금 |
|---|---|---|
| 연결 시작 | `initialize` 인사 후 세션 유지 | 인사와 `Mcp-Session-Id`가 없어짐. 요청마다 필요한 정보를 담음 |
| Roots, Sampling, Logging | 클라이언트 기능으로 소개 | 폐기 예정. 새로 배우지 않음 |
| 서버가 되묻는 방식 | 서버가 클라이언트에 요청 | 도구 결과로 "입력 필요"를 돌려줌 |
| Python 서버 클래스 | `FastMCP` | `MCPServer` |
| Python 클라이언트 | `ClientSession` + 전송 방식별 함수 | `Client` 하나 |

출처: [MCP 2026-07-28 변경 기록](https://modelcontextprotocol.io/specification/2026-07-28/changelog), [python-sdk](https://github.com/modelcontextprotocol/python-sdk)

## 레퍼런스에서 살린 것과 뺀 것

| 레퍼런스 | 처리 | 이유 |
|---|---|---|
| 단일 → 멀티 에이전트의 필요성 | 1부와 3부에서 새로 설명 | 흐름이 좋고 지금도 유효 |
| M×N 연결 문제 | 2부의 움직이는 그림 | MCP를 이해하는 가장 빠른 길 |
| A2A = "에이전트들의 SNS" | 회사 비유(명함, 협조전)로 대체 | 직장인에게는 업무 협조가 더 가깝다 |
| MCP 생명주기, Roots/Sampling | 뺌 | 규격이 바뀜 |
| LangGraph, Supervisor 구현 | 뺌 | 비개발자에게 새 이름이 많고 하네스가 가려짐 |
| 주식 투자 프로젝트 | 사내 보고서로 대체 | 외부 키와 Docker가 필요해 150분에 맞지 않음 |
| 보안 주의사항 | 실습 속 함정으로 | 읽는 것보다 겪는 편이 오래 남음 |
