"""에이전트 하나를 A2A 서버로 켠다.  예: python -m team.server researcher"""
import sys
from typing import NamedTuple

import uvicorn
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks.inmemory_task_store import InMemoryTaskStore
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from team import cards, researcher, reviewer, rule_reviewer, writer
from team.executor import Desk, Work

HOST = "127.0.0.1"  # 내 컴퓨터 안에서만 열린다


class Agent(NamedTuple):
    port: int
    work: Work
    card: object


AGENTS = {
    "researcher": Agent(8101, researcher.work, cards.researcher),
    "writer": Agent(8102, writer.work, cards.writer),
    "reviewer": Agent(8103, reviewer.work, cards.reviewer),
    "rule_reviewer": Agent(8203, rule_reviewer.work, cards.rule_reviewer),
}


def build_app(name: str, port: int | None = None) -> Starlette:
    agent = AGENTS[name]
    card = agent.card(f"http://{HOST}:{port or agent.port}/")
    handler = DefaultRequestHandler(agent_executor=Desk(agent.work), task_store=InMemoryTaskStore(), agent_card=card)
    return Starlette(
        routes=[*create_agent_card_routes(card), *create_jsonrpc_routes(handler, rpc_url="/")],
        middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])],  # 다른 웹페이지가 몰래 일을 시키지 못하게
    )


if __name__ == "__main__":
    uvicorn.run(build_app(sys.argv[1]), host=HOST, port=AGENTS[sys.argv[1]].port, log_level="warning")
