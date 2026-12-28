from google import genai
from google.genai import types

from app.config import GEMINI_API_KEY, GEMINI_MODEL

BACKUP_MODEL = "gemini-3.8-flash"


def ask_llm(prompt, timeout=30):
    """Try the main model, then the backup. Give up after `timeout` seconds each."""
    settings = types.GenerateContentConfig(
        thinking_config=types.ThinkingConfig(thinking_level="low")
    )
    options = types.HttpOptions(
        timeout=timeout * 1000, retry_options=types.HttpRetryOptions(attempts=1)
    )
    with genai.Client(api_key=GEMINI_API_KEY, http_options=options) as client:
        for model in (GEMINI_MODEL, BACKUP_MODEL):
            print(f"Asking {model}...", flush=True)
            try:
                response = client.models.generate_content(
                    model=model, contents=prompt, config=settings
                )
                return response.text
            except Exception as error:
                print("Failed:", str(error)[:150])
                last_error = error
        raise last_error
