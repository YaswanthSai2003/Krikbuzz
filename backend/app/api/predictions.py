from fastapi import APIRouter, Depends

from backend.app.core.config import store
from backend.app.core.security import signed
from backend.app.schemas.requests import Prediction

router = APIRouter()


@router.post("/predictions")
def predict(body: Prediction, user=Depends(signed)):
    return store.predict(user["id"], **body.model_dump())


@router.get("/predictions")
def predictions(user=Depends(signed)):
    with store.conn() as db:
        return {"predictions": store.mine(db, user["id"])}
