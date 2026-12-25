"""Create a local configuration if absent. Preserve existing model settings and credentials."""

import os
import secrets
from pathlib import Path

from dotenv import dotenv_values

path = Path(".env")
if not path.exists():
    with path.open("x", encoding="utf-8") as f:
        path.chmod(0o600)
        f.write(Path(".env.example").read_text(encoding="utf-8"))
env = dotenv_values(path)
if not env.get("POSTGRES_PASSWORD") and not os.getenv("POSTGRES_PASSWORD"):
    with path.open("a", encoding="utf-8") as f:
        f.write("\nPOSTGRES_PASSWORD=" + secrets.token_urlsafe(32) + "\n")
print("Local environment prepared. Configure LLM_BASE_URL and LLM_MODEL for inference.")
