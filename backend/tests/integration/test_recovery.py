import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.realtime.connection_manager import Hub
from backend.app.repositories.store import Store


class Recovery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / "game.db")
        self.store.setup()

    async def test_ball_committed_during_replay(self):
        self.store.tick("Wd")
        self.store.tick("4")
        self.store.tick("1")
        with patch.dict("os.environ", {"REDIS_URL": ""}):
            hub = Hub(self.store)
        arrived = asyncio.Event()
        resume = asyncio.Event()
        finished = asyncio.Event()
        received = []

        class Fan:
            async def accept(self):
                pass

            async def close(self, *args):
                pass

            async def receive(self):
                await finished.wait()
                return {"type": "websocket.disconnect"}

            async def send_text(self, raw):
                b = json.loads(raw)
                if b["type"] == "ball":
                    received.append(b["seq"])
                    if len(received) == 1:
                        arrived.set()
                        await resume.wait()
                    if len(received) == 5:
                        finished.set()

        async with asyncio.timeout(6):
            task = asyncio.create_task(hub.serve(Fan(), 0))
            await arrived.wait()
            self.store.tick("2")
            self.store.tick("0")
            await hub.pump()
            resume.set()
            await task
        self.assertEqual(received, [1, 2, 3, 4, 5])
        self.assertFalse(hub.clients)

    def test_durable_job_lease_on_restart(self):
        self.store.tick("6")
        first = self.store.claim()
        restarted = Store(self.store.path)
        restarted.setup()
        self.assertIsNone(restarted.claim())
        restarted.execute("UPDATE balls SET lease=0")
        self.assertEqual(restarted.claim(), first)
        self.store.finish(1, "Six!", "model")
        restarted.finish(1, "Duplicate", "rules")
        self.assertEqual(restarted.balls(0)[0]["commentary"], "Six!")

    def test_only_one_innings_summary_claimed(self):
        for _ in range(10):
            self.store.tick("W")
        job = self.store.claim_summary()
        self.assertIsNone(self.store.claim_summary())
        self.assertEqual(job["seq"], 10)
        self.store.save_summary(dict(seq=10, title="Innings", highlights=[]))
        self.assertEqual(len(self.store.snapshot()["summaries"]), 1)

    def test_rate_window_expires_at_ten_seconds(self):
        with patch("backend.app.repositories.store.time.time", return_value=100):
            for _ in range(5):
                self.store.limit("messages", 5, 10)
        with patch("backend.app.repositories.store.time.time", return_value=110):
            self.store.limit("messages", 5, 10)
