import json
import os
import sys

import httpx

from .config import load_settings


PROVIDER_PRESETS = {
    "Ollama": ("http://localhost:11434", "llama3.2"),
    "OpenAI": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "OpenRouter": ("https://openrouter.ai/api/v1", "openai/gpt-4o-mini"),
}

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


def _resolve_provider(settings: dict[str, str]) -> tuple[str, str, str, str]:
    api_key = settings.get("api_key") or os.getenv("OPENAI_API_KEY", "")
    configured_base = settings.get("api_base") or os.getenv("HAM_API_BASE")
    provider = settings.get("provider") or os.getenv("HAM_PROVIDER")

    if not provider:
        if api_key and configured_base in (None, "", PROVIDER_PRESETS["Ollama"][0]):
            provider = "OpenAI"
        elif not api_key and configured_base in (None, "", PROVIDER_PRESETS["Ollama"][0]):
            provider = "Ollama"
        else:
            provider = "Custom"

    if provider == "Ollama":
        default_base, default_model = PROVIDER_PRESETS["Ollama"]
        api_key = ""
    elif provider in ("OpenAI", "OpenRouter"):
        default_base, default_model = PROVIDER_PRESETS[provider]
        if configured_base == PROVIDER_PRESETS["Ollama"][0]:
            configured_base = None
    else:
        default_base, default_model = "", ""

    base = configured_base or default_base
    model = settings.get("model") or os.getenv("HAM_MODEL")
    if provider == "OpenAI" and model == PROVIDER_PRESETS["Ollama"][1] and configured_base is None:
        model = None
    model = model or default_model
    if not base:
        raise RuntimeError("Enter an API address for the selected custom provider.")
    if not model:
        raise RuntimeError("Enter a model name for the selected provider.")
    return provider, base, model, api_key


def _compatible_chat_url(base: str) -> str:
    endpoint = base.rstrip("/")
    if endpoint.endswith("/chat/completions"):
        return endpoint
    return f"{endpoint}/chat/completions"


def plan(text: str, timeout: float = 30.0) -> list[dict]:
    settings = load_settings()
    provider, base, model, api_key = _resolve_provider(settings)

    if provider == "Ollama":
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            "stream": False,
            "format": "json",
        }
        url = f"{base.rstrip('/')}/api/chat"
        headers = {}
    else:
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
        }
        url = _compatible_chat_url(base)
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    try:
        response = httpx.post(
            url,
            headers=headers,
            json=payload,
            timeout=timeout,
        )
    except httpx.RequestError:
        if provider == "Ollama":
            raise RuntimeError("Ollama is not reachable. Start Ollama and confirm its API address.")
        raise RuntimeError("Could not reach the selected AI provider. Check its API address and internet connection.")
    if response.status_code == 404:
        raise RuntimeError(
            "The provider returned 404. Check the selected provider, API address, and model name. "
            "For OpenAI-compatible APIs, enter the base URL (usually ending in /v1), not a full endpoint."
        )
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
