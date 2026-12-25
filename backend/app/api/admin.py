from asyncio import to_thread

from fastapi import APIRouter, Depends, Request

from backend.app.core.config import store
from backend.app.core.security import admin
from backend.app.schemas.requests import Simulation

router = APIRouter()


@router.post("/simulate")
async def simulate(request: Request, body: Simulation | None = None, user=Depends(admin)):
    event = await to_thread(store.tick, (body or Simulation()).outcome)
    await request.app.state.hub.notify()
    return event
