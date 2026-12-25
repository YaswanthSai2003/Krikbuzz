"""Test two distinct processes against one shared match. Start with Compose or pass REDIS_TEST_URL."""

import asyncio
import json
import os
import subprocess
import time
from uuid import uuid4

import httpx
from websockets.asyncio.client import connect


async def subscribers():
    if os.getenv("REDIS_TEST_URL"):
        from redis.asyncio import from_url

        async with from_url(os.environ["REDIS_TEST_URL"]) as client:
            return (await client.pubsub_numsub("krikbuzz.demo"))[0][1]
    counts = subprocess.check_output(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "redis",
            "redis-cli",
            "--raw",
            "PUBSUB",
            "NUMSUB",
            "krikbuzz.demo",
        ],
        text=True,
    )
    return int(counts.strip().splitlines()[-1])


async def run():
    async with httpx.AsyncClient(trust_env=False, timeout=12) as client:
        first, second = "http://127.0.0.1:8001", "http://127.0.0.1:8002"
        path = "/api/matches/demo"
        if await subscribers() < 2:
            raise RuntimeError("Expected two Redis subscribers")
        identity = {"email": f"{uuid4().hex}@example.test", "name": "QA Fan", "password": "Qa1!" + uuid4().hex}
        result = (await client.post(first + "/api/auth/signup", json=identity)).raise_for_status().json()
        headers = {"Authorization": "Bearer " + result["token"]}
        state = (await client.get(second + path + "/state", headers=headers)).raise_for_status().json()
        assert state["user"]["id"] == result["user"]["id"]
        head = state["match"]["seq"]

        async def listen(ws):
            rows, chat = [], False
            async with asyncio.timeout(28):
                while len(rows) < 8 or not chat:
                    msg = json.loads(await ws.recv())
                    if msg["type"] == "chat" and msg["message"]["userId"] == result["user"]["id"]:
                        chat = True
                    if msg["type"] == "ball" and len(rows) < 8:
                        rows.append((msg["seq"], msg["totalRuns"], msg["wickets"], msg["timestamp"]))
                        if len(rows) > 1 and time.time() * 1000 - msg["timestamp"] >= 1000:
                            raise RuntimeError("Slow fan-out")
            return rows

        def socket(port):
            return connect(f"ws://127.0.0.1:{port}/ws?matchId=demo&since={head}", proxy=None)

        async with socket(8001) as one, socket(8002) as two:

            async def exercise():
                await asyncio.sleep(0.25)
                (
                    await client.post(
                        first + path + "/chat", json={"text": "What a game!"}, headers=headers
                    )
                ).raise_for_status()
                s = (await client.get(second + path + "/state")).json()["match"]
                target = s["nextPrediction"]
                if target:
                    requests = [
                        client.post(
                            host + path + "/predictions",
                            json=dict(target, bucket="0-5"),
                            headers=headers,
                        )
                        for host in (first, second)
                    ]
                    results = await asyncio.gather(*requests)
                    codes = sorted(r.status_code for r in results)
                    assert codes == [200, 409], codes
                for i in range(4):
                    (
                        await client.post(
                            second + path + "/chat", json={"text": "Nice play"}, headers=headers
                        )
                    ).raise_for_status()
                limited = await client.post(
                    first + path + "/chat", json={"text": "Sixth"}, headers=headers
                )
                assert limited.status_code == 429

            a, b, _ = await asyncio.gather(listen(one), listen(two), exercise())
        assert a == b and [r[0] for r in a] == list(range(head + 1, head + 9))
        gaps = [y[3] - x[3] for x, y in zip(a, a[1:])]
        assert min(gaps) >= 2200 and max(gaps) <= 3000, gaps
        print(
            "Two Redis subscribers, one shared session, cross-process chat and rate limits, eight matching deliveries."
        )
        print("Delivery intervals in ms", gaps)


if __name__ == "__main__":
    asyncio.run(run())
