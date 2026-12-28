"""The only place that talks to Gemini."""
import logging
from contextlib import contextmanager
from contextvars import ContextVar

from google import genai
from google.genai import types

from app.config import GEMINI_API_KEY, GEMINI_MODEL

BACKUP_MODEL = "gemini-3.8-flash"
log = logging.getLogger("uvicorn.error")
_usage = ContextVar("ai_usage", default=None)


@contextmanager
def measure():
    """Count the AI calls and tokens used inside the block."""
    usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
    token = _usage.set(usage)
    try:
        yield usage
    finally:
        _usage.reset(token)


def _count(response):
    usage, meta = _usage.get(), getattr(response, "usage_metadata", None)
    if usage is None or meta is None:
        return
    usage["calls"] += 1
    usage["input_tokens"] += meta.prompt_token_count or 0
    # Thinking is charged as output
    usage["output_tokens"] += (meta.candidates_token_count or 0) + (
        meta.thoughts_token_count or 0)


def ask_llm(prompt, timeout=30):
    """Try the main model, then the backup. Give up after `timeout` seconds each."""
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set")
    settings = types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level="low")
    )
    options = types.HttpOptions(
        timeout=timeout * 1000, retry_options=types.HttpRetryOptions(attempts=1)
    )
    with genai.Client(api_key=GEMINI_API_KEY, http_options=options) as client:
        for model in (GEMINI_MODEL, BACKUP_MODEL):
            try:
                response = client.models.generate_content(
                    model=model, contents=prompt, config=settings
                )
                _count(response)
                return (response.text or "").replace("\0", "")
            except Exception as error:
                # The message could repeat part of the prompt, so only its type is logged
                log.warning("Gemini model %s failed: %s", model, type(error).__name__)
                last_error = error
        raise last_error
