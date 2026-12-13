        # (빈칸) 지금은 한 번 묻고 끝납니다. 도구를 쓰는 반복으로 바꿔 보세요.
        reply = await think(agent, messages, [], job, scene=scene)
        return reply.text
