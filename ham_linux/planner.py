import json
import os
import sys

import httpx

from .config import load_settings


SYSTEM_COMMANDS = (
    "No system commands are supported on Windows. Do not return a system action."
    if sys.platform == "win32"
    else "volume up|volume down|mute|screenshot|battery"
)

SYSTEM_PROMPT = f"""You are a desktop action planner for the user's computer.
Return only a JSON object with an "actions" array.
Supported actions:
{{"action":"launch","app":"firefox"}}
{{"action":"open","path":"a file or folder path"}}
{{"action":"say","message":"text"}}
{{"action":"system","command":"{SYSTEM_COMMANDS}"}}
Never return shell commands, code, or URLs as arbitrary execution.
For conversational text, use {{"action":"say","message":"..."}}.
"""


def plan(text: str, timeout: float = 30.0) -> list[dict]:
    settings = load_settings()
    api_key = os.getenv("OPENAI_API_KEY") or settings.get("api_key", "")
    model = os.getenv("HAM_MODEL") or settings.get("model") or ("gpt-4o-mini" if api_key else "llama3.2")
    base = os.getenv("HAM_API_BASE") or settings.get("api_base")

    if api_key:
        base = base or "https://api.openai.com/v1"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            "response_format": {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {api_key}"}
    else:
        base = base or "http://localhost:11434"
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            "stream": False,
            "format": "json",
        }
        headers = {}

    try:
        response = httpx.post(
            f"{base.rstrip('/')}/chat/completions",
            headers=headers,
            json=payload,
            timeout=timeout,
        )
    except httpx.RequestError:
        response = None
        if not api_key:
            try:
                response = httpx.post(
                    f"{base.rstrip('/')}/api/chat",
                    json=payload,
                    timeout=timeout,
                )
            except httpx.RequestError:
                pass

    if response is None:
        raise RuntimeError("No AI backend is available. Start Ollama or set OPENAI_API_KEY.")
    if response.status_code >= 400:
        raise RuntimeError(f"AI backend returned HTTP {response.status_code}: {response.text[:200]}")

    data = response.json()
    content = data.get("choices", [{}])[0].get("message", {}).get("content")
    if content is None:
        content = data.get("message", {}).get("content")
    if not content:
        raise RuntimeError("AI backend returned an empty response")

    parsed = json.loads(content)
    actions = parsed.get("actions")
    if not isinstance(actions, list):
        raise RuntimeError("AI response did not contain an actions array")
    return actions
