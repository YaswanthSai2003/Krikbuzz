from fastapi import APIRouter, Query, WebSocket

from backend.app.core.config import MAX_SEQ

router = APIRouter()


@router.websocket("/ws")
async def websocket(socket: WebSocket, matchId: str, since: int = Query(default=0, ge=0, le=MAX_SEQ)):
    if matchId != "demo":
        return await socket.close(1008)
    await socket.app.state.hub.serve(socket, since)
