from pathlib import Path

from dotenv import load_dotenv

from backend.app.repositories.store import Store

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")
MAX_SEQ = 2**63 - 1
store = Store()
