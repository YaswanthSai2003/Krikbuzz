from asyncio import to_thread

from fastapi import APIRouter, Request

from backend.app.core.config import store
from backend.app.schemas.requests import Question

router = APIRouter()


def facts():
    # The state and delivery history share one read snapshot. No planned
    # deliveries, other games or private account/chat data reach the planner.
    with store.conn() as db:
        state = store.state(db)
        rows = db.execute(
            "SELECT * FROM balls WHERE game=? AND seq<=? ORDER BY seq",
            (state["game"], state["seq"]),
        )
        balls = [store.unpack(row) for row in rows]
        return state, balls


@router.post("/ask")
async def ask(request: Request, body: Question):
    await to_thread(store.limit, "ask:" + request.client.host, 24, 60)
    state, balls = await to_thread(facts)
    return await request.app.state.ai.ask(body.question, state, balls[-1] if balls else None, balls=balls)
