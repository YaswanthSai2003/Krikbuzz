"""Run the public contract over real TCP against an isolated temporary database."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import httpx
from websockets.sync.client import connect

from backend.app.repositories.store import Store


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        path = str(Path(tmp.name) / "contract.db")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        cls.store = Store(path)
        cls.base = f"http://127.0.0.1:{port}"
        cls.prefix = "/api/matches/demo"
        cls.ws = f"ws://127.0.0.1:{port}/ws?matchId=demo&since="
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.app.main:app",
                "--port",
                str(port),
                "--log-level",
                "warning",
            ],
            env=dict(
                os.environ,
                DATABASE_URL="",
                DATABASE_PATH=path,
                SIMULATOR="off",
                LLM_BASE_URL="",
                APP_ENV="test",
                REDIS_URL="",
                VAPID_PUBLIC_KEY="",
            ),
        )
        cls.addClassCleanup(process.wait, 10)
        cls.addClassCleanup(process.terminate)
        cls.api = httpx.Client(base_url=cls.base, trust_env=False, timeout=10)
        cls.addClassCleanup(cls.api.close)
        for _ in range(150):
            try:
                if cls.api.get("/api/health").json() == {"status": "ok"}:
                    break
            except httpx.ConnectError:
                pass
            time.sleep(0.1)
        else:
            raise RuntimeError("Server did not start")
        user = dict(
            email="test@example.org", name="First fan", password="Test-only-password1!", role="admin"
        )
        result = cls.api.post("/api/auth/signup", json=user).raise_for_status().json()
        assert result["user"]["role"] == "fan" and "password" not in result["user"]
        cls.fan = {"Authorization": "Bearer " + result["token"]}
        user["email"] = "admin@example.org"
        admin = cls.api.post("/api/auth/signup", json=user).raise_for_status().json()
        cls.store.execute("UPDATE users SET role='admin' WHERE email=?", (user["email"],))
        cls.admin = {"Authorization": "Bearer " + admin["token"]}

    def play(self, outcome):
        return (
            self.api.post(self.prefix + "/simulate", json={"outcome": outcome}, headers=self.admin)
            .raise_for_status()
            .json()
        )

    def test_auth(self):
        r = self.api.post(
            "/api/auth/login", json={"email": "test@example.org", "password": "Test-only-password1!"}
        )
        token = r.raise_for_status().json()["token"]
        headers = {"Authorization": "Bearer " + token}
        self.assertEqual(self.api.post(self.prefix + "/simulate", headers=headers).status_code, 403)
        self.assertEqual(self.api.post(self.prefix + "/simulate").status_code, 401)
        self.assertEqual(self.api.post("/api/auth/logout", headers=headers).status_code, 200)
        self.assertEqual(self.api.get(self.prefix + "/state", headers=headers).status_code, 401)
        self.assertEqual(self.api.get("/api/matches/unknown/balls").status_code, 404)
        self.assertEqual(self.api.get("/api/matches").json()["matches"][0]["id"], "demo")

    def test_password_policy(self):
        for password in (
            "Short1!",
            "abcdefgh1!",
            "ABCDEFGH1!",
            "Abcdefghi!",
            "Abcdefghi1",
            "Ab1!" + "x" * 125,
        ):
            with self.subTest(password=password):
                response = self.api.post(
                    "/api/auth/signup",
                    json={"email": "weak@example.org", "name": "QA Fan", "password": password},
                )
                self.assertEqual(response.status_code, 422)
                self.assertNotIn(password, response.text)
        self.assertFalse(self.store.read("SELECT id FROM users WHERE email=?", ("weak@example.org",)))
        # Previously registered accounts are not subject to the new signup rule.
        from backend.app.services.auth import password_hash

        self.store.execute(
            "INSERT INTO users VALUES (?,?,?,?,'fan')",
            ("legacy-test", "legacy@example.org", "Legacy fan", password_hash("old-password")),
        )
        response = self.api.post(
            "/api/auth/login", json={"email": "legacy@example.org", "password": "old-password"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json())

    def test_chat(self):
        with connect(self.ws + "0", proxy=None) as ws:
            for i in range(5):
                self.api.post(
                    self.prefix + "/chat", json={"text": f"Hello {i}"}, headers=self.fan
                ).raise_for_status()
            resp = self.api.post(self.prefix + "/chat", json={"text": "sixth"}, headers=self.fan)
            self.assertEqual(resp.status_code, 429)
            resp = self.api.post(self.prefix + "/chat", json={"text": "you idiot"}, headers=self.admin)
            self.assertEqual(resp.status_code, 422)
            for _ in range(100):
                event = json.loads(ws.recv(timeout=3))
                if event["type"] == "chat":
                    self.assertEqual(event["message"]["text"], "Hello 0")
                    break
            else:
                self.fail("chat not received")

    def test_predictions_replay_and_ai(self):
        def predict():
            return self.api.post(
                self.prefix + "/predictions",
                headers=self.fan,
                json={"innings": 1, "over": 1, "bucket": "6-10"},
            )

        self.assertEqual(predict().status_code, 200)
        self.assertEqual(predict().status_code, 409)
        self.play("Wd")
        self.assertEqual(predict().status_code, 409)
        for outcome in "40100":
            self.play(outcome)
        with connect(self.ws + "2", proxy=None) as ws:
            self.play("1")
            events = []
            while len(events) < 5:
                event = json.loads(ws.recv(timeout=4))
                if event["type"] == "ball":
                    events.append(event["seq"])
            self.assertEqual(events, [3, 4, 5, 6, 7])
        self.assertEqual(
            self.api.get(self.prefix + "/leaderboard").json()["leaderboard"][0]["points"], 10
        )
        self.assertEqual(
            self.api.get(self.prefix + "/balls?since=2").json()["balls"][-1]["overs"], "1.0"
        )
        self.assertEqual(self.api.get(self.prefix + "/balls?since=7").json(), {"balls": []})
        answer = self.api.post(self.prefix + "/ask", json={"question": "Who is the top scorer?"}).json()[
            "answer"
        ]
        self.assertIn("A. Rao with 5 runs", answer)
        missing = self.api.post(self.prefix + "/ask", json={"question": "How much Dhoni scored?"}).raise_for_status().json()
        self.assertEqual(missing["source"], "guard")
        self.assertIn("Dhoni is not listed", missing["answer"])
        for _ in range(30):
            if all(b["commentary"] for b in self.api.get(self.prefix + "/balls").json()["balls"]):
                break
            time.sleep(0.1)
        else:
            self.fail("Missing commentary")
