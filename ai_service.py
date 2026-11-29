import requests
from flask import current_app

from gemini_service import DEFAULT_SYSTEM_PROMPT, ask_gemini_messages


def ask_ai(messages, system=DEFAULT_SYSTEM_PROMPT):
    """Route AI completion requests to Gemini (primary) or OpenAI-compatible API (fallback)."""
    gemini_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    if gemini_key:
        return ask_gemini_messages(
            messages,
            system=system,
            api_key=gemini_key,
            model=current_app.config.get("GEMINI_MODEL"),
        )

    key = (current_app.config.get("AI_API_KEY") or "").strip()
    if not key:
        return None, "AI is not configured. Add GEMINI_API_KEY to backend/.env and restart the server."

    if key.startswith(("AQ.", "AIza")):
        return ask_gemini_messages(
            messages,
            system=system,
            api_key=key,
            model=current_app.config.get("GEMINI_MODEL"),
        )

    url = current_app.config["AI_API_BASE_URL"].rstrip("/") + "/chat/completions"
    payload = {
        "model": current_app.config["AI_MODEL"],
        "messages": [{"role": "system", "content": system}] + messages,
        "temperature": 0.5,
    }
    try:
        r = requests.post(
            url,
            json=payload,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            timeout=60,
        )
        r.raise_for_status()
        data = r.json()
        content = data["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            return None, "AI provider returned an empty response."
        return content, None
    except requests.RequestException as e:
        detail = getattr(e.response, "text", "") if getattr(e, "response", None) is not None else str(e)
        return None, "AI provider request failed: " + detail[:500]
    except (KeyError, IndexError, TypeError, ValueError):
        return None, "AI provider returned an unexpected response."
