import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import HTTPException

from backend.app.repositories.store import Store


class Database(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Store(Path(tmp.name) / "test.db")
        self.db.setup()
        self.db.execute("INSERT INTO users VALUES ('one','one@test.local','One','none','fan')")

    def test_concurrent_predictions(self):
        def attempt(i):
            try:
                self.db.predict("one", 1, 1, "6-10")
                return 200
            except HTTPException as e:
                return e.status_code

        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sorted(pool.map(attempt, range(10))), [200] + [409] * 9)
        self.db.tick("Wd")
        self.assertEqual(attempt(1), 409)
        for i in range(6):
            self.db.tick("1")
        self.assertEqual(self.db.snapshot()["leaderboard"][0]["points"], 10)
        self.db.setup()
        self.assertEqual(self.db.checkpoint()[1], 7)

    def test_concurrent_tickers(self):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda _: self.db.tick(), range(10)))
        self.assertEqual(self.db.checkpoint()[1], 1)

    def test_short_over_and_next_innings(self):
        for i in range(9):
            self.db.tick("W")
        self.db.predict("one", 1, 3, "0-5")
        self.db.tick("W")
        self.assertFalse(self.db.snapshot()["leaderboard"])
        self.db.predict("one", 2, 1, "0-5")
        self.db.tick("1")
        self.assertEqual(self.db.snapshot()["leaderboard"][0]["points"], 10)

    def test_limits(self):
        for i in range(5):
            self.db.limit("chat", 5, 10)
        with self.assertRaises(HTTPException) as e:
            self.db.limit("chat", 5, 10)
        self.assertEqual(e.exception.status_code, 429)
