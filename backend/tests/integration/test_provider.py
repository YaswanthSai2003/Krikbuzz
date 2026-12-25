import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from dotenv import dotenv_values

from backend.app.ai import AI
from backend.app.simulator.engine import deliver, initial
from scripts import setup_ai
from scripts.check_model import run


def canned_response(req):
    data = json.loads(json.loads(req.content)["messages"][1]["content"])
    if "ball" in data:
        out = {"parts": [0, 0, 0], "line": "999 fabricated runs"}
    elif "text" in data:
        out = {"safe": "hurt" not in data["text"]}
    elif "question" in data:
        out = {"intent": "top", "lead": "plain"}
    else:
        out = {"picks": [2, 1, 0]}
    return httpx.Response(
        200, request=req, json={"choices": [{"message": {"content": json.dumps(out)}}]}
    )


class ProviderSetup(unittest.TestCase):
    def test_provider_smoke_path_with_simulated_network(self):
        for _, base in setup_ai.PROVIDERS.values():
            with patch.dict(
                os.environ, {"LLM_BASE_URL": base, "LLM_API_KEY": "test-only", "LLM_MODEL": "test"}
            ):

                async def mocked(client, url, **options):
                    req = httpx.Request("POST", url, headers=options["headers"], json=options["json"])
                    self.assertEqual(str(req.url), base + "/chat/completions")
                    self.assertEqual(req.headers["authorization"], "Bearer test-only")
                    return canned_response(req)

                with patch.object(httpx.AsyncClient, "post", mocked), patch("builtins.print"):
                    asyncio.run(run())

    def test_question_smoke_path_with_simulated_network(self):
        from backend.app.ai.budget import GEMINI

        async def mocked(client, url, **options):
            data = json.loads(options["json"]["messages"][1]["content"])
            if "resolved_query" in data:
                out = {"queries": [data["resolved_query"]], "lead": "plain"}
            elif "resolved_intent" in data:
                out = {"intent": data["resolved_intent"], "lead": "plain"}
            else:
                kind = "comparison" if "ChatGPT" in data["question"] else "limitations"
                out = {"intent": "conversation", "kind": kind}
            return httpx.Response(
                200, request=httpx.Request("POST", url),
                json={"choices": [{"message": {"content": json.dumps(out)}}]}
            )

        with patch.dict(os.environ, {
            "LLM_BASE_URL": GEMINI, "LLM_API_KEY": "test-only", "LLM_MODEL": "test",
        }), patch.object(httpx.AsyncClient, "post", mocked), patch("builtins.print"):
            asyncio.run(run(questions=True))

    def test_atomic_replacement_preserves_other_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / ".env"
            file.write_text("SIMULATOR=on\nLLM_API_KEY=previous\n", encoding="utf-8")
            with patch.object(setup_ai, "ENV_FILE", file):
                setup_ai.save_settings({"LLM_API_KEY": "test-only", "LLM_MODEL": "valid"})
                self.assertEqual(dotenv_values(file)["SIMULATOR"], "on")
                self.assertNotIn("previous", file.read_text())

    def test_invalid_part_selection_never_reaches_commentary(self):
        async def attempt():
            async with httpx.AsyncClient(trust_env=False) as client:
                ai = AI(client)

                async def malformed(*args):
                    return {"parts": [0, 1, 999], "line": "9879 runs"}

                ai.generate = malformed
                line, source = await ai.describe(deliver(initial(), "1"))
                self.assertEqual(source, "rules")
                self.assertNotIn("9879", line)

        asyncio.run(attempt())
