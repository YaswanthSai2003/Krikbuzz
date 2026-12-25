import asyncio
import logging
import os

log = logging.getLogger("uvicorn.error")


def redis_client():
    if os.getenv("REDIS_URL"):
        from redis.asyncio import from_url

        return from_url(os.environ["REDIS_URL"], socket_connect_timeout=1)


async def publish(redis):
    if redis:
        try:
            async with asyncio.timeout(0.45):
                await redis.publish("krikbuzz.demo", "changed")
        except Exception:
            log.warning("Redis publish failed. Polling remains enabled.")


async def listen(redis, wake):
    async with redis.pubsub() as channel:
        await channel.subscribe("krikbuzz.demo")
        async for event in channel.listen():
            if event["type"] == "message":
                wake.set()
    return 0.1
