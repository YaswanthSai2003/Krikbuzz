"""One reader per process, a bounded mailbox per spectator and durable replay."""

import asyncio
import json
import logging
from asyncio import to_thread

from fastapi import WebSocketDisconnect

from . import redis_pubsub
from .replay import replay

log = logging.getLogger("uvicorn.error")


async def retry_loop(step):
    while True:
        try:
            delay = await step()
        except Exception:
            log.exception("Background operation failed. Retrying.")
            delay = 1
        await asyncio.sleep(delay)


class Hub:
    def __init__(self, store):
        self.store = store
        self.cursor, _ = store.checkpoint()
        self.clients = {}
        self.wake = asyncio.Event()
        self.jobs = asyncio.Queue(maxsize=4)
        self.redis = redis_pubsub.redis_client()

    async def notify(self):
        self.wake.set()
        await redis_pubsub.publish(self.redis)

    async def listen(self):
        return await redis_pubsub.listen(self.redis, self.wake)

    async def pump(self):
        self.wake.clear()
        rows = await to_thread(
            self.store.read,
            "SELECT id,payload FROM events WHERE id>? ORDER BY id LIMIT 128",
            (self.cursor,),
        )
        for row in rows:
            event_id = row["id"]
            msg = json.loads(row["payload"])
            seq = msg["seq"] if msg["type"] == "ball" else None
            for mailbox, overflow in tuple(self.clients.items()):
                if self.cursor + 1 != event_id or mailbox.full():
                    overflow.set()
                else:
                    mailbox.put_nowait((event_id, seq, row["payload"]))
            self.cursor = event_id
            if seq is not None and not self.jobs.full():
                self.jobs.put_nowait(seq)
        if len(rows) < 128:
            try:
                await asyncio.wait_for(self.wake.wait(), timeout=0.18)
            except TimeoutError:
                pass
        return 0

    async def serve(self, socket, since):
        await socket.accept()
        mailbox = asyncio.Queue(maxsize=256)
        overflow = asyncio.Event()
        # Subscribe first. Anything committed during the read is queued as well.
        self.clients[mailbox] = overflow

        async def send():
            position = await replay(socket, self.store, since)
            if position is None:
                return
            cursor, last = position
            while True:
                event_id, seq, payload = await mailbox.get()
                if event_id <= cursor:
                    continue
                if seq is not None:
                    if seq != last + 1:
                        raise RuntimeError("Gap in live match")
                    last = seq
                await socket.send_text(payload)

        async def disconnected():
            while (await socket.receive())["type"] != "websocket.disconnect":
                pass

        tasks = [asyncio.create_task(f()) for f in (send, disconnected, overflow.wait)]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (WebSocketDisconnect, OSError):
            pass
        finally:
            self.clients.pop(mailbox, None)
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            try:
                await socket.close(1013 if overflow.is_set() else 1000)
            except (RuntimeError, WebSocketDisconnect, OSError):
                pass
