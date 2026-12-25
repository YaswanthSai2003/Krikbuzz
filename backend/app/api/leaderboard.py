from fastapi import APIRouter

from backend.app.core.config import store

router = APIRouter()


@router.get("/leaderboard")
def leaderboard():
    with store.conn() as db:
        return {"leaderboard": store.leaders(db)}
