import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class ActionResult:
    ok: bool
    message: str


def _windows_application(app: str) -> str | None:
    roots = [
        Path(value)
        for key in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
        if (value := os.environ.get(key))
    ]
    app_name = Path(app).name.lower().removesuffix(".exe")
    locations = {
        "chrome": ("Google/Chrome/Application/chrome.exe",),
        "edge": ("Microsoft/Edge/Application/msedge.exe",),
        "firefox": ("Mozilla Firefox/firefox.exe",),
    }
    for root in roots:
        for relative_path in locations.get(app_name, ()):
            candidate = root / relative_path
            if candidate.is_file():
                return str(candidate)
    return None


def _start_process(arguments: list[str], **kwargs) -> subprocess.Popen:
    if sys.platform == "win32":
        return subprocess.Popen(arguments, **kwargs)
    return subprocess.Popen(arguments, start_new_session=True, **kwargs)


def launch(app: str) -> ActionResult:
    executable = shutil.which(app)
    if executable is None and sys.platform == "win32":
        executable = _windows_application(app)
    if not executable:
        return ActionResult(False, f"Application not found: {app}")
    _start_process([executable])
    return ActionResult(True, f"Opened {app}")


def open_path(path: str) -> ActionResult:
    target = Path(path).expanduser()
    if not target.exists():
        return ActionResult(False, f"Path not found: {target}")
    if sys.platform == "win32":
        os.startfile(str(target))
        return ActionResult(True, f"Opened {target}")
    opener = shutil.which("xdg-open")
    if not opener:
        return ActionResult(False, "xdg-open is not available")
    _start_process([opener, str(target)])
    return ActionResult(True, f"Opened {target}")


def say(message: str) -> ActionResult:
    if sys.platform == "win32":
        speaker = shutil.which("powershell.exe") or shutil.which("powershell")
        if speaker:
            script = (
                "Add-Type -AssemblyName System.Speech; "
                "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$voice.Speak($env:HAM_SAY_TEXT)"
            )
            environment = os.environ.copy()
            environment["HAM_SAY_TEXT"] = message
            _start_process(
                [speaker, "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
                env=environment,
            )
            return ActionResult(True, f"Speaking: {message}")
        return ActionResult(True, message)

    speaker = shutil.which("espeak")
    if speaker:
        _start_process([speaker, message])
        return ActionResult(True, f"Speaking: {message}")
    return ActionResult(True, message)


def system_command(command: str) -> ActionResult:
    if sys.platform == "win32":
        return ActionResult(False, f"System action is not supported on Windows: {command}")
    allowed = {
        "volume up": ["pamixer", "--increase", "5"],
        "volume down": ["pamixer", "--decrease", "5"],
        "mute": ["pamixer", "--toggle-mute"],
        "screenshot": ["gnome-screenshot", "-f", "/tmp/ham-screenshot.png"],
        "battery": ["bash", "-c", "upower -i /org/freedesktop/UPower/devices/battery_BAT0 2>/dev/null | grep -E 'state|percentage'"],
    }
    if command not in allowed:
        return ActionResult(False, f"Unknown system command: {command}")
    executable = allowed[command][0]
    if not shutil.which(executable):
        return ActionResult(False, f"Required command not found: {executable}")
    completed = subprocess.run(allowed[command], capture_output=True, text=True)
    if completed.returncode != 0:
        return ActionResult(False, completed.stderr.strip() or f"Could not run {command}")
    return ActionResult(True, completed.stdout.strip() or f"Done: {command}")


def _required_value(action: dict, field: str) -> tuple[str | None, ActionResult | None]:
    value = action.get(field)
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, ActionResult(False, f"Missing required value: {field}")
    if not isinstance(value, str):
        return None, ActionResult(False, f"Invalid value for {field}: expected a string")
    return value.strip(), None


def execute(actions: Iterable[dict]) -> list[ActionResult]:
    results = []
    for action in actions:
        if not isinstance(action, dict):
            results.append(ActionResult(False, "Invalid action: expected an object"))
            continue
        kind = action.get("action")
        if kind == "launch":
            value, error = _required_value(action, "app")
            results.append(error or launch(value))
        elif kind == "open":
            value, error = _required_value(action, "path")
            results.append(error or open_path(value))
        elif kind == "say":
            value, error = _required_value(action, "message")
            results.append(error or say(value))
        elif kind == "system":
            value, error = _required_value(action, "command")
            results.append(error or system_command(value))
        else:
            results.append(ActionResult(False, f"Unsupported action: {kind}"))
    return results
