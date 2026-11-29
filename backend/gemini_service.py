import os

from dotenv import load_dotenv
from flask import current_app, has_app_context
from google import genai
from google.genai import types
from google.genai.errors import APIError

load_dotenv()

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
FALLBACK_GEMINI_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.8-flash",
)
DEFAULT_SYSTEM_PROMPT = (
    "You are HṚDAYA AI, a warm and approachable personal study tutor. "
    "Speak naturally like a supportive human mentor, explain concepts clearly "
    "with everyday examples, and walk through steps patiently."
)


def _resolve_gemini_settings(api_key=None, model=None):
    """Resolve Gemini API key and model name from explicit args, Flask config, or env."""
    cfg = current_app.config if has_app_context() else {}
    resolved_key = (api_key or cfg.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") or "").strip()
    resolved_model = (
        model
        or cfg.get("GEMINI_MODEL")
        or os.getenv("GEMINI_MODEL")
        or DEFAULT_GEMINI_MODEL
    ).strip() or DEFAULT_GEMINI_MODEL
    return resolved_key, resolved_model


def _build_contents(messages):
    """Convert OpenAI-style message dicts into google-genai Content objects."""
    if isinstance(messages, str):
        return messages
    contents = []
    for item in messages:
        role = str(item.get("role") or "user").strip().lower()
        text = str(item.get("content") or "").strip()
        if not text:
            continue
        gemini_role = "model" if role in ("assistant", "model") else "user"
        contents.append(types.Content(role=gemini_role, parts=[types.Part.from_text(text=text)]))
    return contents or [types.Content(role="user", parts=[types.Part.from_text(text="")])]


def ask_gemini_messages(messages, system=DEFAULT_SYSTEM_PROMPT, api_key=None, model=None):
    """Call Google Gemini via google-genai and return (text, error_message)."""
    key, primary_model = _resolve_gemini_settings(api_key=api_key, model=model)
    if not key:
        return None, "AI is not configured. Add GEMINI_API_KEY to backend/.env and restart the server."

    client = genai.Client(api_key=key)
    contents = _build_contents(messages)
    config = types.GenerateContentConfig(
        system_instruction=system or DEFAULT_SYSTEM_PROMPT,
        temperature=0.5,
        http_options=types.HttpOptions(
            timeout=30000,
            retry_options=types.HttpRetryOptions(attempts=2),
        ),
    )

    candidates = [primary_model] + [m for m in FALLBACK_GEMINI_MODELS if m != primary_model]
    last_error = "Gemini API request failed."

    for idx, candidate in enumerate(candidates):
        try:
            response = client.models.generate_content(
                model=candidate,
                contents=contents,
                config=config,
            )
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                return None, "Gemini API returned an empty response."
            return text, None
        except APIError as e:
            last_error = f"Gemini API request failed: {str(e)[:450]}"
            status_code = getattr(e, "code", None)
            if status_code in (404, 429, 503, 504) and idx < len(candidates) - 1:
                continue
            return None, last_error
        except Exception as e:
            last_error = f"Gemini API request failed: {str(e)[:450]}"
            if idx < len(candidates) - 1 and any(w in str(e).lower() for w in ("timeout", "timed out", "429", "503", "504", "unavailable", "exhausted")):
                continue
            return None, last_error

    return None, last_error


def ask_gemini(prompt, system=DEFAULT_SYSTEM_PROMPT):
    """Convenience single-prompt helper returning text or an explanatory fallback message."""
    text, err = ask_gemini_messages(
        [{"role": "user", "content": str(prompt or "")}],
        system=system,
    )
    return text if text is not None else (err or "Sorry, AI service is temporarily unavailable.")
