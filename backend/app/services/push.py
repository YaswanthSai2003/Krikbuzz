"""Optional Web Push for opted-in devices. Separate from the delivery path."""

import asyncio
import json
import logging
import os
import time
from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator

from backend.app.repositories.store import encode

log = logging.getLogger("uvicorn.error")
HOSTS = frozenset(
    (
        "fcm.googleapis.com",
        "updates.push.services.mozilla.com",
        "web.push.apple.com",
        "wns2-par02p.notify.windows.com",
    )
)


class Keys(BaseModel):
    p256dh: str = Field(pattern=r"^[a-zA-Z0-9_-]{87}=?$")
    auth: str = Field(pattern=r"^[a-zA-Z0-9_-]{22}={0,2}$")


class Subscription(BaseModel):
    endpoint: str = Field(max_length=2048)
    keys: Keys

    @field_validator("endpoint")
    @classmethod
    def allowed_url(cls, value):
        parts = urlsplit(value)
        if (
            parts.scheme != "https"
            or parts.netloc not in HOSTS
            or not parts.path.startswith("/")
            or parts.fragment
            or any(c.isspace() for c in value)
        ):
            raise ValueError("Unsupported push service")
        return value


def public_key():
    if os.getenv("VAPID_PRIVATE_FILE") and os.getenv("VAPID_CONTACT"):
        return os.getenv("VAPID_PUBLIC_KEY")
    return None


def register(store, user, sub):
    if not public_key():
        raise HTTPException(503, "Push has not been configured.")
    store.limit("push:" + user, 10, 60)
    store.execute(
        """INSERT INTO subscriptions VALUES(?,?,?,?)
        ON CONFLICT(endpoint) DO UPDATE SET data=excluded.data, "user"=excluded."user", expires=excluded.expires""",
        (sub.endpoint, user, sub.model_dump_json(), time.time() + 45 * 86400),
    )
    return {"subscribed": True}


def send(store, sub, message):
    from pywebpush import WebPushException, webpush

    try:
        webpush(
            subscription_info=json.loads(sub["data"]),
            data=encode(message),
            vapid_private_key=os.environ["VAPID_PRIVATE_FILE"],
            vapid_claims={"sub": os.environ["VAPID_CONTACT"]},
            ttl=60,
            timeout=4,
        )
    except WebPushException as exc:
        if getattr(exc.response, "status_code", None) in (404, 410):
            store.execute("DELETE FROM subscriptions WHERE endpoint=?", (sub["endpoint"],))
        else:
            log.warning("Push delivery failed.")
    except Exception:
        log.warning("Invalid push configuration or subscription.")


def claim(store):
    with store.conn(True) as db:
        now = time.time()
        db.execute("DELETE FROM alerts WHERE expires<?", (now,))
        row = db.execute("SELECT * FROM alerts ORDER BY seq LIMIT 1").fetchone()
        if row:
            db.execute("DELETE FROM alerts WHERE seq=?", (row["seq"],))
            return json.loads(row["payload"]), db.execute(
                "SELECT * FROM subscriptions WHERE expires>?", (now,)
            ).fetchall()


async def dispatch(store):
    job = await asyncio.to_thread(claim, store)
    if job:
        message, subs = job
        for start in range(0, len(subs), 4):
            await asyncio.gather(
                *(asyncio.to_thread(send, store, sub, message) for sub in subs[start : start + 4])
            )
    return 1
