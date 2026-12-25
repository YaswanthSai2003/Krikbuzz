import asyncio
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import httpx

from backend.app.ai import AI
from backend.app.ai.budget import Budget, GEMINI
from backend.app.ai.batch import options_for
from backend.app.ai.commentary import fragments, from_parts
from backend.app.repositories.store import Store
from scripts.check_model import check_batch


def selected(data):
    return {
        "balls": {key: "A" for key in data["deliveries"]},
        "recaps": {seq: [2, 1, 0] for seq in data["recaps"]},
    }


def response(data, code=200):
    return httpx.Response(code, json={"choices": [{"message": {"content": json.dumps(data)}}]})


class Batches(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Store(Path(directory.name) / "demo.db")
        self.store.setup()
        self.store.configure_batches(120)
        env = patch.dict("os.environ", {"LLM_BASE_URL": GEMINI, "LLM_API_KEY": "test-only",
                                      "LLM_MODEL": "test", "LLM_BATCH_SIZE": "120"})
        env.start()
        self.addCleanup(env.stop)

    def advance(self):
        self.store.execute("UPDATE matches SET due=0")
        self.assertEqual(self.store.tick(), 2.4)

    def acquire(self):
        # A predictable set includes innings ends and a mixture of outcomes.
        outcomes = iter(["W", "4", "Wd", "0", "6", "W"] * 20)
        with patch("backend.app.simulator.engine.draw", side_effect=lambda: next(outcomes)):
            return self.store.claim_batch()

    async def test_private_plan_and_publication(self):
        identity, lease, plan, recaps = self.acquire()
        self.assertEqual(len(plan), 120)
        self.assertTrue(recaps)
        self.assertEqual(self.store.snapshot()["balls"], [])
        self.assertEqual(self.store.snapshot()["summaries"], [])
        self.assertEqual(self.store.checkpoint(), (0, 0))
        self.assertEqual(self.store.balls(0), [])
        self.advance()
        self.assertEqual(self.store.balls(0)[0]["source"], "rules")
        # Even while the network job is still waiting, tick publishes the next ball.
        entered, release = asyncio.Event(), asyncio.Event()

        async def mock(req):
            entered.set()
            await release.wait()
            data = json.loads(json.loads(req.content)["messages"][1]["content"])
            return response(selected(data))

        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as http:
            ai = AI(http, self.store)
            task = asyncio.create_task(ai.describe_batch(plan, recaps))
            await entered.wait()
            self.advance()
            self.assertEqual(self.store.checkpoint()[1], 2)
            release.set()
            lines, summaries = await task
            self.store.finish_batch(identity, lease, lines, summaries)
        self.assertEqual(self.store.snapshot()["summaries"], [])
        self.assertEqual(len(self.store.balls(0)), 2)
        self.assertEqual(self.store.quota_status(ai.budget)["batchUsed"], 1)
        for n in range(3, 121):
            self.advance()
            if n < min(recaps):
                self.assertEqual(self.store.snapshot()["summaries"], [])
        self.assertEqual(len(self.store.balls(0)), 120)
        for actual, expected in zip(self.store.balls(0), plan):
            self.assertEqual(actual.pop("source"), "model")
            self.assertEqual(actual.pop("commentary"), options_for(expected)[0])
            actual.pop("timestamp")
            self.assertEqual(actual, expected)
        self.assertTrue(all(s["source"] == "model" for s in self.store.snapshot()["summaries"]))
        self.assertEqual(self.store.read("SELECT * FROM planned_deliveries"), [])

    async def test_partial_batch_retries_only_missing_rows(self):
        _, _, plan, recaps = self.acquire()
        requests = []

        async def mock(req):
            data = json.loads(json.loads(req.content)["messages"][1]["content"])
            requests.append(data)
            out = selected(data)
            if len(requests) == 1:
                out["balls"].pop("b001")
                out["balls"]["b002"] = True
                out["balls"]["b003"] = 999
                out["balls"]["b004"] = "fake score 9999"
                out["recaps"]["r01"] = [0, 0, 1]
            elif len(requests) == 2:
                out["balls"]["b003"] = -1
                out["balls"]["b004"] = " c "
                out["balls"]["b002"] = 1
            return response(out)

        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as http:
            lines, summaries = await AI(http, self.store).describe_batch(plan, recaps)
        self.assertEqual(set(requests[1]["deliveries"]), {"b001", "b002", "b003", "b004"})
        self.assertEqual(set(requests[1]["recaps"]), {"r01"})
        self.assertEqual(sum(s == "model" for _, s in lines.values()), 119)
        self.assertEqual(lines[3][1], "rules")
        self.assertTrue(all(s["source"] == "model" for s in summaries.values()))
        self.assertNotIn("9999", lines[4][0])

    async def test_429_cooldown_survives_restart(self):
        _, _, plan, recaps = self.acquire()
        requests = []

        async def mock(req):
            requests.append(req)
            return httpx.Response(429, headers={"Retry-After": "120"})
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as http:
            ai = AI(http, self.store)
            lines, summaries = await ai.describe_batch(plan, recaps)
            self.assertTrue(all(s == "rules" for _, s in lines.values()))
            self.assertTrue(all(s["source"] == "rules" for s in summaries.values()))
            restarted = Store(self.store.path)
            restarted.setup()
            self.assertEqual(await AI(http, restarted).generate("test", {}), {})
            self.assertEqual(len(requests), 1)

    async def test_admin_override_invalidates_unpublished_lines(self):
        identity, lease, plan, recaps = self.acquire()
        self.advance()
        self.store.tick("Nb")
        lines = {b["seq"]: (from_parts([0, 0, 0], fragments(b)), "model") for b in plan}
        self.store.finish_batch(identity, lease, lines, {})
        actual = self.store.balls(0)
        self.assertEqual(actual[0]["source"], "model")
        self.assertIsNone(actual[1]["commentary"])
        self.assertEqual(actual[1]["outcome"], "Nb")
        self.assertEqual(self.store.checkpoint()[1], 2)
        replacement = self.store.claim_batch()
        self.assertNotEqual(replacement[0], identity)
        self.assertEqual(replacement[2][0]["seq"], 3)

    async def test_batch_check_runs_actual_adapter(self):
        async def mock(req):
            inputs = json.loads(json.loads(req.content)["messages"][1]["content"])
            return response(selected(inputs))
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as http:
            with patch("builtins.print"):
                await check_batch(AI(http))

    def test_budget_shared_concurrent_and_rolling(self):
        budget = Budget(size=120, daily=6, batch_daily=4, rpm=3)
        restarted = Store(self.store.path)
        restarted.setup()
        with patch("backend.app.repositories.batch_jobs.time.time", return_value=100000):
            with ThreadPoolExecutor(max_workers=8) as workers:
                result = list(workers.map(lambda i:
                    (self.store if i % 2 else restarted).reserve_ai("interactive", budget), range(8)))
            self.assertEqual(sum(result), 2)
            self.assertTrue(self.store.reserve_ai("batch", budget))
            self.assertFalse(restarted.reserve_ai("batch", budget))
        with patch("backend.app.repositories.batch_jobs.time.time", return_value=100061):
            for _ in range(3):
                self.assertTrue(restarted.reserve_ai("batch", budget))
            self.assertFalse(self.store.reserve_ai("batch", budget))
            self.assertFalse(self.store.reserve_ai("interactive", budget))
            self.assertEqual(self.store.quota_status(budget)["used"], 6)
        with patch("backend.app.repositories.batch_jobs.time.time", return_value=186462):
            self.assertTrue(self.store.reserve_ai("batch", budget))
            self.assertEqual(self.store.quota_status(budget)["used"], 1)

    def test_prefetch_and_reclaim(self):
        identity, lease, plan, _ = self.acquire()
        restarted = Store(self.store.path)
        restarted.setup()
        restarted.configure_batches(120)
        self.assertIsNone(restarted.claim_batch())
        self.store.execute("UPDATE ai_batches SET lease=0")
        reclaimed = restarted.claim_batch()
        self.assertEqual(reclaimed[0], identity)
        self.assertEqual(reclaimed[2], plan)
        # An expired claim cannot complete the new lease.
        self.store.finish_batch(identity, lease, {}, {})
        self.assertEqual(self.store.read("SELECT completed FROM ai_batches")[0]["completed"], 0)

    async def test_protocol_upgrade_repairs_recent_and_future_rules_once(self):
        identity, lease, plan, _ = self.acquire()
        # A completed old batch has a mix of genuinely model-backed and fallback rows.
        first_lines = {b["seq"]: (options_for(b)[0], "rules" if b["seq"] % 3 == 0 else "model")
                       for b in plan}
        self.store.finish_batch(identity, lease, first_lines, {})
        for _ in range(10):
            self.advance()
        old = self.store.snapshot()["match"]
        self.store.execute("DELETE FROM ai_protocol")  # legacy database has not seen v2
        self.store.configure_batches(120)
        self.assertEqual(self.store.snapshot()["match"], old)
        job = self.store.claim_batch(prefetch=False)
        self.assertIsNotNone(job)
        self.assertEqual(len(job[2]), 40)
        self.assertEqual({b["seq"] for b in job[2]}, set(range(3, 121, 3)))
        repaired = {b["seq"]: (options_for(b)[1], "model") for b in job[2]}
        self.store.finish_batch(job[0], job[1], repaired, {})
        self.assertTrue(all(b["source"] == "model" for b in self.store.balls(0)))
        self.store.configure_batches(120)
        self.assertIsNone(self.store.claim_batch(prefetch=False))
        for _ in range(110):
            self.advance()
        self.assertTrue(all(b["source"] == "model" for b in self.store.balls(0)))
        self.assertEqual(self.store.checkpoint()[1], 120)

    def test_three_distinct_valid_lines_for_all_outcomes(self):
        from backend.app.simulator.engine import deliver, initial
        from backend.app.simulator.rules import OUTCOMES
        state = initial(game=3, seq=7000)
        for outcome in OUTCOMES:
            ball = deliver(state, outcome)
            alternatives = options_for(ball)
            self.assertEqual(len(set(alternatives)), 3)
            for line in alternatives:
                self.assertIn(f"{ball['team']} {ball['totalRuns']}/{ball['wickets']}", line)
