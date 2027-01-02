"""One way to ask Gemini for a structured answer. Returns None when no usable answer came back."""
import base64
import json
from typing import Optional, Tuple

import httpx
from sqlmodel import Session

from app.config_utils import get_gemini_api_key

# Google retires dated model names, so use the alias that always points at a current one.
GEMINI_MODEL = "gemini-flash-latest"


async def ask_gemini_json(
    session: Session,
    prompt: str,
    schema: dict,
    image: Optional[Tuple[str, bytes]] = None,
    timeout: float = 45,
) -> Optional[dict]:
    """image is (mime type, bytes). Callers must handle None and never fill the gap with invented text.

    Commit before calling: unsaved changes in the session are dropped.
    """
    api_key = get_gemini_api_key(session)
    if not api_key:
        return None
    session.rollback()  # free the database connection while waiting for Google

    parts = [{"text": prompt}]
    if image:
        parts.append({"inlineData": {"mimeType": image[0], "data": base64.b64encode(image[1]).decode()}})
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            res = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
                headers={"x-goog-api-key": api_key},
                json={
                    "contents": [{"role": "user", "parts": parts}],
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "responseSchema": schema,
                        "thinkingConfig": {"thinkingLevel": "low"},  # these are short tasks
                    },
                },
            )
        res.raise_for_status()
        answer = res.json()["candidates"][0]["content"]["parts"]
        data = json.loads("".join(p.get("text", "") for p in answer if not p.get("thought")))
        return data if isinstance(data, dict) else None
    except Exception as e:
        # The type and status only: the message could repeat what the student wrote.
        code = getattr(getattr(e, "response", None), "status_code", "")
        print(f"Gemini request failed: {type(e).__name__} {code}")
        return None
