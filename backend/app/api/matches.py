from fastapi import APIRouter

from backend.app.core.config import store

router = APIRouter()


@router.get("/api/matches")
def matches():
    with store.conn() as db:
        return {"matches": [store.state(db)]}
