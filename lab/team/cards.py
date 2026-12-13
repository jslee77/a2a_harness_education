"""명함(Agent Card): 누구이고 무엇을 잘하는지 정해진 양식으로 알린다."""
from a2a.types import AgentCapabilities, AgentCard, AgentInterface, AgentSkill


def make_card(url: str, name: str, description: str, skill: str, example: str) -> AgentCard:
    return AgentCard(
        name=name,
        description=description,
        version="1.0.0",
        supported_interfaces=[AgentInterface(url=url, protocol_binding="JSONRPC", protocol_version="1.0")],
        capabilities=AgentCapabilities(streaming=True),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain"],
        skills=[AgentSkill(id="main", name=skill, description=description, tags=["보고서"], examples=[example])],
    )


def researcher(url: str) -> AgentCard:
    # ▼ 실습 3-1
    return make_card(
        url,
        name="리서처",
        description="사내 문서를 찾아 읽고 사실과 출처를 정리합니다.",
        skill="사내 자료 조사",
        example="재택근무 확대를 검토하는 데 필요한 사실을 정리해 주세요.",
    )
    # ▲


def writer(url: str) -> AgentCard:
    return make_card(
        url,
        name="작성자",
        description="조사 메모를 받아 한 장짜리 보고서를 씁니다.",
        skill="보고서 작성",
        example="이 조사 메모로 검토 보고서를 써 주세요.",
    )


def reviewer(url: str) -> AgentCard:
    return make_card(
        url,
        name="검수자",
        description="보고서를 원본 문서와 대조해 승인하거나 반려합니다.",
        skill="보고서 검수",
        example="이 보고서를 검수해 주세요.",
    )


def rule_reviewer(url: str) -> AgentCard:
    return make_card(
        url,
        name="규칙 검수자",
        description="AI 모델 없이 정해진 규칙으로 보고서를 검수합니다.",
        skill="보고서 검수",
        example="이 보고서를 검수해 주세요.",
    )
