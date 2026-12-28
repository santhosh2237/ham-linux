from types import SimpleNamespace

import ham_linux.planner as planner
from ham_linux.config import save_settings
from ham_linux.planner import plan


def test_no_backend_returns_clear_error(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("HAM_API_BASE", "http://127.0.0.1:1")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        plan("open firefox")
    except RuntimeError as error:
        assert "No AI backend" in str(error)
    else:
        raise AssertionError("Expected RuntimeError")


def test_saved_provider_settings_are_used(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HAM_API_BASE", raising=False)
    monkeypatch.delenv("HAM_MODEL", raising=False)
    save_settings({
        "api_base": "https://example.test/v1",
        "api_key": "test-key",
        "model": "test-model",
    })
    request = {}

    def fake_post(url, **kwargs):
        request["url"] = url
        request.update(kwargs)
        return SimpleNamespace(
            status_code=200,
            json=lambda: {"choices": [{"message": {"content": '{"actions": []}'}}]},
        )

    monkeypatch.setattr(planner.httpx, "post", fake_post)
    assert plan("hello") == []
    assert request["url"] == "https://example.test/v1/chat/completions"
    assert request["headers"]["Authorization"] == "Bearer test-key"
    assert request["json"]["model"] == "test-model"
