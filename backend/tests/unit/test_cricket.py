import unittest

from backend.app.services.predictions import BUCKETS, points
from backend.app.simulator.engine import deliver, initial


class Scoring(unittest.TestCase):
    def test_live_stat_strip(self):
        state = initial()
        for result in ["4", "Nb", "1", "Wd", "0"]:
            ball = deliver(state, result)
        card = state["cards"][0]
        self.assertEqual(card["partnership"], {"runs": 7, "balls": 3})
        deliver(state, "W")
        self.assertEqual(card["partnership"], {"runs": 0, "balls": 0})
        self.assertEqual(card["lastBowler"], ball["bowler"])
        self.assertEqual(card["bowlers"][ball["bowler"]], {"balls": 4, "runs": 7, "wickets": 1})
        for result in ["1", "0", "6"]:
            deliver(state, result)
        self.assertEqual(len(card["bowlers"]), 2)
        self.assertEqual(sum(p["runs"] for p in card["bowlers"].values()), card["runs"])

    def setUp(self):
        self.s = initial()

    def balls(self, *outcomes):
        return [deliver(self.s, x) for x in outcomes]

    def test_extras_and_strike(self):
        first, dot, single, two, wide = self.balls("Nb", "0", "1", "2", "Wd")
        self.assertEqual(first["nextPrediction"]["over"], 2)
        self.assertEqual(first["runRate"], 0)
        self.assertEqual(dot["batter"], single["batter"])
        self.assertNotEqual(single["batter"], two["batter"])
        self.assertEqual((wide["overs"], wide["runRate"], wide["totalRuns"]), ("0.3", 10, 5))
        last = self.balls("W", "4", "1")[-1]
        self.assertTrue(last["overComplete"])
        self.assertEqual(last["overRuns"], 10)
        self.assertEqual(last["nextPrediction"]["over"], 2)
        other = self.balls("Wd")[0]
        self.assertEqual(other["overRuns"], 1)
        self.assertEqual(other["nextPrediction"]["over"], 3)
        self.assertEqual(other["batter"], last["batter"])

    def test_chase_and_cycle(self):
        self.balls(*(["W"] * 10))
        end, start = self.balls("Wd", "4")
        self.assertEqual(end["result"], "Australia won by 10 wickets")
        self.assertEqual((start["game"], start["seq"], start["innings"]), (2, 12, 1))

    def test_full_tie(self):
        balls = self.balls(*(["0"] * 240))
        self.assertIsNone(balls[114]["nextPrediction"])
        self.assertEqual(balls[119]["overs"], "20.0")
        self.assertEqual(balls[-1]["result"], "Match tied")

    def test_shots_include_only_scoring_hits(self):
        balls = self.balls("Wd", "Nb", "W", "0", "1", "2", "3", "4", "6")
        self.assertTrue(all(b["shot"] is None for b in balls[:4]))
        mapped = self.s["cards"][0]["shots"]
        self.assertEqual(mapped, [[b["shot"]["angle"], b["runs"]] for b in balls[4:]])
        self.assertEqual(sum(r for _, r in mapped), self.s["cards"][0]["runs"] - 2)
        self.assertTrue(all(-180 < a < 180 for a, _ in mapped))
        self.balls(*(["W"] * 9), "0")
        self.assertEqual(self.s["cards"][1]["shots"], [])
        self.assertEqual(len(self.s["cards"][0]["shots"]), 5)

    def test_bucket_edges(self):
        for runs, expected in [
            (0, [10, 3, 0]),
            (5, [10, 3, 0]),
            (6, [3, 10, 3]),
            (10, [3, 10, 3]),
            (11, [0, 3, 10]),
        ]:
            self.assertEqual([points(runs, b) for b in BUCKETS], expected)
