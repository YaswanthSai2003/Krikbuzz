"""Measure delivery and replay. Run only against your own instance with synchronized clocks."""

import argparse
import asyncio
import json
import time

import httpx
from websockets.asyncio.client import connect


async def main(base, clients, sample):
    url = base.replace("http", "ws", 1) + "/ws?matchId=demo&since="
    async with httpx.AsyncClient(trust_env=False) as api:

        async def current():
            data = (await api.get(base + "/api/matches")).raise_for_status().json()
            return data["matches"][0]["seq"]

        initial = await current()
        sockets = []

        async def open_socket():
            ws = await connect(url + str(initial), proxy=None, open_timeout=10)
            sockets.append(ws)

        async def collect(ws, start):
            last, delays, times = initial, [], []
            async with asyncio.timeout(12 + sample * 4):
                while len(delays) < sample:
                    b = json.loads(await ws.recv())
                    if b["type"] != "ball":
                        continue
                    if b["seq"] != last + 1:
                        raise RuntimeError(f"Sequence gap after {last}")
                    last += 1
                    if last > start:
                        times.append(b["timestamp"])
                        delays.append(time.time() * 1000 - b["timestamp"])
            return delays, times

        try:
            await asyncio.gather(*(open_socket() for _ in range(clients)))
            barrier = await current()
            results = await asyncio.gather(*(collect(ws, barrier) for ws in sockets))
        finally:
            await asyncio.gather(*(ws.close() for ws in sockets))
        times = results[0][1]
        if any(group[1] != times for group in results):
            raise SystemExit("Clients did not receive the same deliveries.")
        gaps = [b - a for a, b in zip(times, times[1:])]
        if gaps:
            print(f"Longest interval between balls {max(gaps)} ms")
        delays = sorted(ms for group, _ in results for ms in group)
        print(
            f"{clients} clients, {len(delays)} deliveries. "
            f"p50 {delays[len(delays) // 2]:.1f} ms, p95 {delays[int(len(delays) * 0.95)]:.1f} ms, "
            f"max {max(delays):.1f} ms"
        )
        if gaps and max(gaps) > 3000:
            raise SystemExit("Simulator missed its three-second target.")
        if min(delays) < -5 or max(delays) >= 1000:
            raise SystemExit("Latency outside target. Check server/client clocks and network.")
        async with connect(url + str(initial), proxy=None) as ws:
            end = await current()
            last = initial
            async with asyncio.timeout(12):
                while last < end + 1:
                    event = json.loads(await ws.recv())
                    if event["type"] == "ball":
                        if event["seq"] != last + 1:
                            raise RuntimeError(f"Gap on reconnect after {last}")
                        last += 1
            print(f"Replayed {end - initial} balls in sequence, then received live ball {last}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--balls", type=int, default=6)
    args = parser.parse_args()
    asyncio.run(main(args.base.rstrip("/"), args.clients, args.balls))
