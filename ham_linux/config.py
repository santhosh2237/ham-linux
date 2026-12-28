import json
import os
import sys
from pathlib import Path


def settings_path() -> Path:
    if sys.platform == "win32":
        config_home = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return config_home / "ham" / "settings.json"


def load_settings() -> dict[str, str]:
    path = settings_path()
    if not path.exists():
        return {}
    try:
        settings = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Could not read Ham settings at {path}: {error}") from error
    if not isinstance(settings, dict):
        raise RuntimeError(f"Invalid Ham settings in {path}")
    return {key: value for key, value in settings.items() if isinstance(value, str)}


def save_settings(settings: dict[str, str]) -> None:
    path = settings_path()
    temporary = path.with_suffix(".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.parent.chmod(0o700)
        with temporary.open("w", encoding="utf-8") as file:
            os.chmod(temporary, 0o600)
            json.dump(settings, file, indent=2)
            file.write("\n")
        temporary.replace(path)
        path.chmod(0o600)
    except OSError as error:
        raise RuntimeError(f"Could not save Ham settings at {path}: {error}") from error
