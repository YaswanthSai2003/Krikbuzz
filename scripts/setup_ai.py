"""Interactive local provider onboarding. No key is passed as a shell argument or printed."""

import asyncio
import getpass
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx
from dotenv import dotenv_values
from fastapi import HTTPException

from scripts.check_model import run

PROVIDERS = {
    "1": ("Groq", "https://api.groq.com/openai/v1"),
    "2": ("OpenRouter", "https://openrouter.ai/api/v1"),
}
ENV_FILE = Path(".env")


def save_settings(values):
    # One atomic replace, restricted to the three settings owned by this command.
    if ENV_FILE.is_symlink():
        raise SystemExit("Refusing to overwrite a symlink.")
    original = ENV_FILE if ENV_FILE.exists() else Path(".env.example")
    lines = original.read_text(encoding="utf-8-sig").splitlines()
    kept = [
        line
        for line in lines
        if not re.match(r"^\s*(?:export\s+)?LLM_(BASE_URL|MODEL|API_KEY)\s*=", line)
    ]
    contents = "\n".join(kept + [f"{k}={v}" for k, v in values.items()]) + "\n"
    with NamedTemporaryFile(
        "w", encoding="utf-8", dir=ENV_FILE.parent, prefix=".env.", delete=False
    ) as f:
        f.write(contents)
        name = Path(f.name)
    try:
        os.replace(name, ENV_FILE)
    finally:
        name.unlink(missing_ok=True)


def list_models(base, key):
    try:
        with httpx.Client(timeout=12, trust_env=False) as client:
            response = client.get(base + "/models", headers={"Authorization": "Bearer " + key})
        response.raise_for_status()
        data = response.json()["data"]
        names = []
        for row in data:
            value = row.get("id", "")
            supported = row.get("supported_parameters") or []
            if supported and "response_format" not in supported:
                continue
            if not re.fullmatch(r"[A-Za-z0-9._:/-]{1,180}", value):
                continue
            if any(
                term in value.lower()
                for term in ("whisper", "embedding", "guard", "tts", "safeguard", "moderation")
            ):
                continue
            names.append(value)
        return sorted(set(names))
    except httpx.HTTPStatusError as exc:
        raise SystemExit(
            f"Provider returned HTTP {exc.response.status_code} listing models. Check your account and key."
        ) from None
    except (httpx.HTTPError, TypeError, ValueError, KeyError):
        raise SystemExit("The provider model list was unavailable. Check connectivity.") from None


def main():
    if not sys.stdin.isatty():
        raise SystemExit("Use an interactive terminal to keep your key hidden.")
    if Path(".git").exists():
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", ".env"], capture_output=True)
        if not tracked.returncode:
            raise SystemExit("Remove .env from Git tracking before continuing.")
    choice = input("Provider [1] Groq or [2] OpenRouter > ").strip()
    if choice not in PROVIDERS:
        raise SystemExit("Choose 1 or 2.")
    name, base = PROVIDERS[choice]
    old = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
    previous = old.get("LLM_API_KEY") if old.get("LLM_BASE_URL") == base else None
    prompt = (
        "Paste " + name + " API key (hidden" + (", Enter reuses saved key" if previous else "") + ") > "
    )
    key = getpass.getpass(prompt).strip() or previous
    if not key or not re.fullmatch(r"[A-Za-z0-9._=-]{10,512}", key):
        raise SystemExit("Check your API key. No changes were saved.")
    if (key.startswith("gsk_") and choice == "2") or (key.startswith("sk-or-") and choice == "1"):
        raise SystemExit("Key prefix and provider do not match. No request was sent.")
    names = list_models(base, key)
    if not names:
        raise SystemExit("No suitable model IDs found. Check permissions and JSON output support.")
    print("Choose a fast chat model with JSON mode. This list does not guarantee access, cost or quota.")
    for i, model in enumerate(names, 1):
        print(f"{i:3}  {model}")
    selection = input("Model number or exact model ID > ").strip()
    model = (
        names[int(selection) - 1]
        if selection.isdigit() and 1 <= int(selection) <= len(names)
        else selection
    )
    if model not in names:
        raise SystemExit("Select an ID in the provider's list.")
    print("The check sends up to 10 inference requests. After restart, commentary alone can use")
    print(
        "about 36,000 calls per day, even with no viewers. Check costs, rate limits and spending caps."
    )
    if input("Type TEST to run the provider check and save if successful > ").strip() != "TEST":
        raise SystemExit("Cancelled. No changes saved.")
    config = {"LLM_BASE_URL": base, "LLM_MODEL": model, "LLM_API_KEY": key}
    os.environ.update(config)
    try:
        asyncio.run(run())
    except HTTPException as err:
        raise SystemExit(
            f"Moderation check failed (HTTP {err.status_code}). No settings saved."
        ) from None
    except AssertionError:
        raise SystemExit(
            "The provider failed the grounding or highlights check. No settings saved."
        ) from None
    save_settings(config)
    print("Model checks passed. Private .env updated. Restart the server to enable the model.")


if __name__ == "__main__":
    main()
