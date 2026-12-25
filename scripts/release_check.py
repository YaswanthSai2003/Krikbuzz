"""Check application readiness, grounded answers, delivery replay and WebSocket fan-out."""

import argparse
import asyncio
import sys
from urllib.parse import urlparse

import httpx

from tests.load.fanout import main as fanout


async def check(base, local=False):
    parsed = urlparse(base)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.netloc
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise SystemExit("Use the root URL with no extra path.")
    if not local and (parsed.scheme != "https" or parsed.hostname in {"localhost", "127.0.0.1", "::1"}):
        raise SystemExit(
            "Release mode requires the public HTTPS address. Add --local to check a local build."
        )
    errors = []

    def confirm(value, label):
        print(("PASS" if value else "FAIL") + "  " + label, flush=True)
        if not value:
            errors.append(label)

    async with httpx.AsyncClient(base_url=base, timeout=15, trust_env=False) as client:

        async def get(path):
            return (await client.get(path)).raise_for_status().json()

        confirm((await get("/api/health")) == {"status": "ok"}, "Exact health response")
        html = (await client.get("/")).raise_for_status().text
        confirm('id="root"' in html and "/assets/" in html, "Built React application served")
        confirm((await client.get("/sw.js")).is_success, "Offline worker available")
        ready = await get("/api/ready")
        confirm(ready.get("status") == "ok", "Simulator running")
        confirm(
            any(m["id"] == "demo" for m in (await get("/api/matches"))["matches"]), "Public demo match"
        )
        root = "/api/matches/demo"
        state = await get(root + "/state")
        head = state["match"]["seq"]
        start = max(0, head - 10)
        balls = (await get(root + f"/balls?since={start}"))["balls"]
        seq = [b["seq"] for b in balls]
        confirm(
            seq and seq == list(range(start + 1, seq[-1] + 1)) and seq[-1] >= head,
            "Gap-free REST replay",
        )
        confirm(
            isinstance((await get(root + "/leaderboard"))["leaderboard"], list), "Leaderboard readable"
        )
        blocked = (
            (await client.post(root + "/simulate", json={})).status_code
            if local and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
            else None
        )
        if blocked is not None:
            confirm(blocked in (401, 403), "Anonymous simulation rejected")
        missing = (await client.post(root + "/ask", json={"question": "How much Dhoni scored?"})).raise_for_status().json()
        confirm(missing.get("source") == "guard" and "Dhoni is not listed" in missing.get("answer", ""),
                "Missing player grounded to current roster")
        if not local or ready["modelConfigured"]:
            confirm(ready["modelConfigured"], "Language model configured")
            complete = [b for b in balls if b["seq"] <= head - 3]
            confirm(
                complete and all(b.get("commentary") and b.get("source") == "model" for b in complete),
                "Recent settled deliveries have model commentary",
            )
            for question, expected, fragment in [
                ("What is the current score?", "model", "overs"),
                ("Which batter has the highest strike rate?", "model", "strike rate"),
                ("Who will win tomorrow?", "guard", "rather than unrelated"),
            ]:
                answer = (
                    (await client.post(root + "/ask", json={"question": question}))
                    .raise_for_status()
                    .json()
                )
                confirm(
                    fragment in answer.get("answer", "").casefold()
                    and answer.get("source") == expected,
                    question,
                )
        else:
            print("SKIP  No model configured. This local run cannot certify the AI requirements.")
    await fanout(base, 50, 10)
    if errors:
        raise SystemExit(f"{len(errors)} failed checks. Resolve them before submission.")
    print(
        "Automated local checks passed."
        if local
        else "Automated public checks passed. Complete the manual release checklist."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(check(args.base.rstrip("/"), args.local))
    except (httpx.HTTPError, TimeoutError, OSError, ValueError, KeyError) as exc:
        print(
            f"Check failed: {type(exc).__name__}. Verify the server, TLS, URL and contract.",
            file=sys.stderr,
        )
        raise SystemExit(1)
