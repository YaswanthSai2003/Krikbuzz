"""A shared rolling budget for free-tier inference, including failed attempts."""
import os
from dataclasses import dataclass

GEMINI = "https://generativelanguage.googleapis.com/v1beta/openai"


@dataclass(frozen=True)
class Budget:
    size: int = 0
    daily: int = 480
    batch_daily: int = 330
    rpm: int = 12

    @classmethod
    def from_env(cls, base, enabled):
        # Preserve the single-ball adapter for other providers unless explicitly enabled.
        size = int(os.getenv("LLM_BATCH_SIZE") or ("120" if base == GEMINI else "0"))
        if size != 0 and not 30 <= size <= 160:
            raise ValueError("LLM_BATCH_SIZE must be 0 or between 30 and 160.")
        daily = int(os.getenv("LLM_DAILY_LIMIT", "480"))
        batch_daily = int(os.getenv("LLM_BATCH_DAILY_LIMIT", "330"))
        rpm = int(os.getenv("LLM_RPM_LIMIT", "12"))
        if not 1 <= batch_daily < daily or not 2 <= rpm <= 60:
            raise ValueError("Invalid language model request budget.")
        return cls(size if enabled else 0, daily, batch_daily, rpm)
