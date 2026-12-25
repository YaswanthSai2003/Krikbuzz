"""Measure delivery and replay against your own instance, calibrating clock offset."""

import argparse
import asyncio
import json
import time

import httpx
from websockets.asyncio.client import connect


def monotonic_ms():
    return time.monotonic_ns() / 1_000_000


async def calibrate(api, base, samples=7):
    """Bound server epoch minus client monotonic time without assuming symmetric RTT."""
    bounds = []
    for _ in range(samples):
        start = monotonic_ms()
        response = (await api.get(base + "/api/clock")).raise_for_status()
        end = monotonic_ms()
        stamp = response.json()["serverTimeMs"]
        # Integer server milliseconds are truncated; include the rounding uncertainty.
        bounds.append((stamp - end, stamp + 1 - start))
    return min(bounds, key=lambda pair: pair[1] - pair[0])


async def main(base, clients, sample):
    url = base.replace("http", "ws", 1) + "/ws?matchId=demo&since="
    async with httpx.AsyncClient(trust_env=False) as api:

        async def current():
            data = (await api.get(base + "/api/matches")).raise_for_status().json()
            return data["matches"][0]["seq"]

        before = await calibrate(api, base)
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
                        delays.append(monotonic_ms() - b["timestamp"])
            return delays, times

        try:
            await asyncio.gather(*(open_socket() for _ in range(clients)))
            barrier = await current()
            results = await asyncio.gather(*(collect(ws, barrier) for ws in sockets))
        finally:
            await asyncio.gather(*(ws.close() for ws in sockets))
        after = await calibrate(api, base)
        # Use the envelope of both calibrations, rather than blindly subtracting
        # a guessed offset. A clock jump makes the measurement inconclusive.
        if before[1] < after[0] or after[1] < before[0]:
            raise SystemExit("Server clock calibration changed; rerun the test.")
        lower, upper = min(before[0], after[0]), max(before[1], after[1])
        midpoint = (lower + upper) / 2
        times = results[0][1]
        if any(group[1] != times for group in results):
            raise SystemExit("Clients did not receive the same deliveries.")
        gaps = [b - a for a, b in zip(times, times[1:])]
        if gaps:
            print(f"Longest interval between balls {max(gaps)} ms")
        raw = sorted(ms for group, _ in results for ms in group)
        delays = [ms + midpoint for ms in raw]
        worst_bound = raw[-1] + upper + 1
        print(f"Clock calibration uncertainty: {upper - lower:.1f} ms (full range)")
        print(
            f"{clients} clients, {len(delays)} deliveries. "
            f"p50 {delays[len(delays) // 2]:.1f} ms, p95 {delays[int(len(delays) * 0.95)]:.1f} ms, "
            f"max {max(delays):.1f} ms"
        )
        if gaps and max(gaps) > 3000:
            raise SystemExit("Simulator missed its three-second target.")
        print(f"Conservative maximum latency bound: {worst_bound:.1f} ms")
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
        if raw[0] + upper + 1 < 0 or worst_bound >= 1000:
            raise SystemExit("Latency target not established within clock uncertainty.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--clients", type=int, default=50)
    parser.add_argument("--balls", type=int, default=6)
    args = parser.parse_args()
    asyncio.run(main(args.base.rstrip("/"), args.clients, args.balls))
