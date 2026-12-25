from fastapi import APIRouter, Depends

from backend.app.core.config import store
from backend.app.core.security import signed
from backend.app.services import push

router = APIRouter()


@router.get("/push")
def push_config():
    return {"publicKey": push.public_key()}


@router.post("/push")
def subscribe(body: push.Subscription, user=Depends(signed)):
    return push.register(store, user["id"], body)


@router.post("/push/remove")
def unsubscribe(body: push.Subscription, user=Depends(signed)):
    store.execute('DELETE FROM subscriptions WHERE endpoint=? AND "user"=?', (body.endpoint, user["id"]))
    return {"subscribed": False}
