"""Thin Groq client wrapper: retries, daily-limit detection, token and latency tracking."""
import os
import time
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class DailyLimitReached(RuntimeError):
    """Groq's per-day limit is used up; retrying today won't help."""


@dataclass
class Usage:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    seconds: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def add(self, resp, seconds: float) -> None:
        self.calls += 1
        self.seconds += seconds
        u = getattr(resp, "usage", None)
        if u is not None:
            self.prompt_tokens += getattr(u, "prompt_tokens", 0) or 0
            self.completion_tokens += getattr(u, "completion_tokens", 0) or 0


def get_client():
    """Create a Groq client. Needs GROQ_API_KEY in .env or the environment."""
    from groq import Groq

    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise RuntimeError("GROQ_API_KEY is missing. Put it in .env (see .env.example).")
    return Groq(api_key=key, timeout=30)


def _retryable(err: Exception) -> bool:
    if getattr(err, "status_code", None) in RETRYABLE_STATUS:
        return True
    return type(err).__name__ in {"RateLimitError", "APIConnectionError", "APITimeoutError", "InternalServerError"}


def chat(client, usage: Usage, retries: int = 3, **kwargs):
    """One chat completion with retries on rate limits and server errors."""
    kwargs.setdefault("model", DEFAULT_MODEL)
    kwargs.setdefault("temperature", 0)
    kwargs.setdefault("max_completion_tokens", 1200)
    if "gpt-oss" in kwargs["model"]:
        kwargs.setdefault("reasoning_effort", "low")
    for attempt in range(retries + 1):
        try:
            start = time.perf_counter()
            resp = client.chat.completions.create(**kwargs)
            usage.add(resp, time.perf_counter() - start)
            return resp
        except Exception as err:  # noqa: BLE001
            text = str(err).lower()
            if "per day" in text:
                raise DailyLimitReached(str(err)[:200]) from err
            if attempt == retries or not _retryable(err):
                raise
            time.sleep(15 * (attempt + 1) if "per minute" in text else 2 * 2**attempt)
