from asyncio import to_thread

from backend.app.repositories.store import encode


async def replay(socket, store, since):
    cursor, high = await to_thread(store.checkpoint)
    last = since
    if last > high:
        await socket.close(1008, "Sequence is ahead of the match")
        return
    while last < high:
        page = await to_thread(store.balls, last, high)
        if not page:
            raise RuntimeError("Gap in stored match")
        for ball in page:
            if ball["seq"] != last + 1:
                raise RuntimeError("Non-contiguous replay")
            await socket.send_text(encode(ball))
            last = ball["seq"]
    return cursor, last
