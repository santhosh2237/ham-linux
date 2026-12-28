import os
import stat

from ham_linux.config import load_settings, save_settings


def test_settings_are_saved_privately_and_loaded(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr("ham_linux.config.sys.platform", "linux")

    save_settings({"api_base": "http://localhost:11434", "api_key": "secret"})

    path = tmp_path / "ham" / "settings.json"
    assert load_settings()["api_key"] == "secret"
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700


def test_malformed_settings_are_not_silently_ignored(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr("ham_linux.config.sys.platform", "linux")
    directory = tmp_path / "ham"
    directory.mkdir()
    (directory / "settings.json").write_text("{")

    try:
        load_settings()
    except RuntimeError as error:
        assert "Could not read Ham settings" in str(error)
    else:
        raise AssertionError("Expected malformed settings to be reported")
