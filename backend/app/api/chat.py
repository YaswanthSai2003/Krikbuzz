from asyncio import to_thread

from fastapi import APIRouter, Depends, Request

from backend.app.core.config import store
from backend.app.core.security import signed
from backend.app.schemas.requests import Message

router = APIRouter()


@router.post("/chat")
async def chat(request: Request, body: Message, user=Depends(signed)):
    await to_thread(store.limit, "chat:" + user["id"], 5, 10)
    await request.app.state.ai.moderate(body.text.strip())
    data = await to_thread(store.message, user, body.text.strip())
    await request.app.state.hub.notify()
    return data
