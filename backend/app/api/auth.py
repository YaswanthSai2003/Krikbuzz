import asyncio
from asyncio import to_thread

from fastapi import APIRouter, Depends, Header, Request

from backend.app.core.config import store
from backend.app.core.security import signed
from backend.app.schemas.requests import Credentials, Signup
from backend.app.services import auth

router = APIRouter()
auth_slots = asyncio.Semaphore(2)


@router.post("/api/auth/signup")
async def signup(request: Request, body: Signup):
    await to_thread(store.limit, "signup:" + request.client.host, 12, 60)
    async with auth_slots:
        return await to_thread(auth.signup, store, body.email, body.password, body.name)


@router.post("/api/auth/login")
async def login(request: Request, body: Credentials):
    await to_thread(store.limit, "login:" + request.client.host, 30, 60)
    async with auth_slots:
        return await to_thread(auth.login, store, body.email, body.password)


@router.post("/api/auth/logout")
def logout(authorization: str = Header(), user=Depends(signed)):
    store.execute("DELETE FROM sessions WHERE digest=?", (auth.digest(authorization.partition(" ")[2]),))
    return dict(status="ok")
