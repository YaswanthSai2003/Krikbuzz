import time

from fastapi import APIRouter, HTTPException, Request

from backend.app.core.config import store

router = APIRouter()


@router.get("/api/health")
def health():
    store.read("SELECT id FROM matches WHERE id='demo'")
    return {"status": "ok"}


@router.get("/api/clock")
def clock():
    """Server wall time for clock-independent delivery latency measurements."""
    return {"serverTimeMs": time.time_ns() // 1_000_000}


@router.get("/api/ready")
def ready(request: Request):
    delta = time.time() - store.read("SELECT due FROM matches WHERE id='demo'")[0]["due"]
    if delta > 3:
        raise HTTPException(503, "Simulator delayed.")
    info = store.read("SELECT source FROM balls WHERE commentary IS NOT NULL ORDER BY seq DESC LIMIT 1")
    ai = request.app.state.ai
    budget = store.quota_status(ai.budget) if ai.budget.size else None
    return dict(
        status="ok",
        modelConfigured=ai.enabled,
        latestCommentary=info[0]["source"] if info else None,
        storage="postgres" if store.url else "sqlite",
        redisConfigured=bool(request.app.state.hub.redis),
        **({"aiBudget": budget} if budget else {}),
    )
