"""에이전트 루프: 생각하고, 도구를 쓰고, 결과를 보고, 다시 생각한다."""
from team import guard, trace
from team.errors import AgentStop
from team.llm import think
from team.settings import load_harness
from team.toolbox import Toolbox


async def run_agent(agent: str, task: str, tools: Toolbox, job: str, scene: str = "", schema: dict | None = None) -> str:
    max_turns = load_harness().max_turns
    messages = [{"role": "user", "content": task}]
    for _ in range(max_turns):
        # ▼ 실습 1-3
        reply = await think(agent, messages, tools.specs, job, scene=scene, schema=schema)
        if not reply.tool_calls:
            return reply.text
        results = [await use_tool(agent, tools, call, job) for call in reply.tool_calls]
        messages = [
            *messages,
            {"role": "assistant", "content": reply.content},
            {"role": "user", "content": results},
        ]
        # ▲
    raise AgentStop(f"{max_turns}단계 안에 끝내지 못해 멈췄습니다. harness.toml의 max_turns를 확인하세요.")


async def use_tool(agent: str, tools: Toolbox, call: dict, job: str) -> dict:
    """권한을 확인한 뒤 도구를 쓰고, 결과를 모델이 읽는 모양으로 돌려준다."""
    name, args = call["name"], call["input"]
    reason = guard.why_blocked(args)
    if reason:
        trace.record(job, agent, "blocked", tool=name, args=args, text=reason)
        text, failed = reason, True
    else:
        text, failed = await tools.call(name, args)
        trace.record(job, agent, "tool", tool=name, args=args, text=text, failed=failed)
    return {"type": "tool_result", "tool_use_id": call["id"], "content": text, "is_error": failed}
