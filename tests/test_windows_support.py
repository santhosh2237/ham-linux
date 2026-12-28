import os
from ham_linux import actions, config


def test_windows_launch_uses_known_browser_install_path(tmp_path, monkeypatch):
    browser = tmp_path / "Google" / "Chrome" / "Application" / "chrome.exe"
    browser.parent.mkdir(parents=True)
    browser.touch()
    monkeypatch.setattr(actions.sys, "platform", "win32")
    monkeypatch.setattr(actions.shutil, "which", lambda _app: None)
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path))
    launched = []
    monkeypatch.setattr(actions.subprocess, "Popen", lambda command, **kwargs: launched.append((command, kwargs)))

    result = actions.launch("chrome")

    assert result.ok
    assert launched == [([str(browser)], {})]


def test_windows_open_path_uses_file_association(tmp_path, monkeypatch):
    target = tmp_path / "document.txt"
    target.touch()
    opened = []
    monkeypatch.setattr(actions.sys, "platform", "win32")
    monkeypatch.setattr(os, "startfile", lambda path: opened.append(path), raising=False)

    result = actions.open_path(str(target))

    assert result.ok
    assert opened == [str(target)]


def test_windows_system_actions_are_explicitly_unsupported(monkeypatch):
    monkeypatch.setattr(actions.sys, "platform", "win32")
    monkeypatch.setattr(
        actions.subprocess,
        "run",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("must not run a command")),
    )

    result = actions.system_command("mute")

    assert not result.ok
    assert "not supported on Windows" in result.message


def test_windows_settings_use_appdata(tmp_path, monkeypatch):
    appdata = tmp_path / "Roaming"
    monkeypatch.setattr(config.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(appdata))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))

    assert config.settings_path() == appdata / "ham" / "settings.json"
