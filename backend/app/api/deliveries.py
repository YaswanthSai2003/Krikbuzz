from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import StreamingResponse

from backend.app.core.config import MAX_SEQ, store
from backend.app.core.security import signed
from backend.app.repositories.store import encode

router = APIRouter()


@router.get("/balls")
def balls(since: int = Query(default=0, ge=0, le=MAX_SEQ)):
    _, high = store.checkpoint()

    def pages():
        last = since
        yield '{"balls":['
        while last < high:
            chunk = store.balls(last, high, 512)
            if not chunk:
                raise RuntimeError("Replay gap")
            yield ("," if last != since else "") + ",".join(map(encode, chunk))
            last = chunk[-1]["seq"]
        yield "]}"

    return StreamingResponse(pages(), media_type="application/json")


@router.get("/state")
def snapshot(request: Request, authorization: str | None = Header(default=None)):
    user = signed(authorization) if authorization else None
    return dict(
        store.snapshot(user and user["id"]), user=user, modelConfigured=request.app.state.ai.enabled
    )
