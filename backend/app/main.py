import asyncio
import os
import time
from asyncio import to_thread
from contextlib import asynccontextmanager

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.app.ai import AI
from backend.app.api import (
    admin,
    ask,
    auth,
    chat,
    deliveries,
    health,
    leaderboard,
    matches,
    notifications,
    predictions,
)
from backend.app.core.config import ROOT, store
from backend.app.core.security import match_ok
from backend.app.realtime import websocket
from backend.app.realtime.connection_manager import Hub, retry_loop
from backend.app.services import push


@asynccontextmanager
async def lifespan(app):
    store.setup()
    hub = app.state.hub = Hub(store)
    async with httpx.AsyncClient(timeout=6, trust_env=False) as client:
        ai = app.state.ai = AI(client, store)
        await to_thread(store.configure_batches, ai.budget.size)
        auto_simulate = os.getenv("SIMULATOR", "on") == "on"

        async def simulate():
            start = time.monotonic()
            delay = await to_thread(store.tick)
            if delay == 2.4:
                await hub.notify()
            return max(0, min(delay, 2.4) - (time.monotonic() - start))

        async def commentary():
            b = await to_thread(store.claim)
            if not b:
                # Live commits wake a single waiter. Periodic scans recover expired leases.
                try:
                    await asyncio.wait_for(hub.jobs.get(), timeout=5)
                    hub.jobs.task_done()
                except TimeoutError:
                    pass
                return 0
            text, source = await ai.describe(b)
            await to_thread(store.finish, b["seq"], text, source)
            await hub.notify()
            return 0

        async def prepared_commentary():
            job = await to_thread(store.claim_batch, auto_simulate)
            if not job:
                return 1
            identity, lease, balls, recaps = job
            lines, summaries = await ai.describe_batch(balls, recaps)
            await to_thread(store.finish_batch, identity, lease, lines, summaries)
            await hub.notify()
            return 0

        async def summary():
            s = await to_thread(store.claim_summary)
            if s:
                rows = await to_thread(
                    store.read,
                    "SELECT * FROM balls WHERE game=? AND innings=? ORDER BY seq",
                    (s["game"], s["innings"]),
                )
                data = await ai.summary([store.unpack(r) for r in rows])
                await to_thread(store.save_summary, data)
                await hub.notify()
            return 2

        workers = [hub.pump, summary, commentary, commentary, commentary, commentary]
        if ai.budget.size:
            workers.append(prepared_commentary)
        if auto_simulate:
            workers.append(simulate)
        if push.public_key():
            import pywebpush  # noqa: F401 - fail fast if push dependencies are missing

            workers.append(lambda: push.dispatch(store))
        if hub.redis:
            workers.append(hub.listen)
        tasks = [asyncio.create_task(retry_loop(step)) for step in workers]
        try:
            yield
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            if hub.redis:
                await hub.redis.aclose()
            store.close()


app = FastAPI(title="Krikbuzz Live", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Validation errors for credentials must never echo the submitted password or body.
    if request.url.path in {"/api/auth/signup", "/api/auth/login"}:
        return JSONResponse(
            {
                "detail": [
                    {key: error[key] for key in ("type", "loc", "msg")}
                    for error in exc.errors()
                ]
            },
            status_code=422,
        )
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def headers(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length")
        if not length or not length.isdigit() or int(length) > 8192:
            return JSONResponse({"detail": "Use a JSON body of up to 8 KB."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'self' ws: wss:; "
        "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    )
    response.headers["Cache-Control"] = (
        "no-store" if request.url.path.startswith("/api/") else "no-cache"
    )
    return response


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(matches.router)
app.include_router(websocket.router)
router = APIRouter(prefix="/api/matches/{match_id}", dependencies=[Depends(match_ok)])
for feature in (deliveries, leaderboard, predictions, chat, ask, admin, notifications):
    router.include_router(feature.router)
app.include_router(router)
dist = ROOT / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
