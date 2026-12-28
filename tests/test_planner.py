from types import SimpleNamespace

import ham_linux.planner as planner
from ham_linux.config import save_settings
from ham_linux.planner import plan


def test_no_backend_returns_clear_error(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HAM_PROVIDER", raising=False)
    monkeypatch.setenv("HAM_API_BASE", "http://127.0.0.1:1")
    monkeypatch.setenv("HAM_MODEL", "test-model")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        plan("open firefox")
    except RuntimeError as error:
        assert "Could not reach the selected AI provider" in str(error)
    else:
        raise AssertionError("Expected RuntimeError")


def test_saved_provider_settings_are_used(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HAM_API_BASE", raising=False)
    monkeypatch.delenv("HAM_MODEL", raising=False)
    monkeypatch.delenv("HAM_PROVIDER", raising=False)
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


def test_ollama_uses_native_api_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("HAM_PROVIDER", raising=False)
    monkeypatch.delenv("HAM_API_BASE", raising=False)
    monkeypatch.delenv("HAM_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    request = {}

    def fake_post(url, **kwargs):
        request["url"] = url
        request.update(kwargs)
        return SimpleNamespace(
            status_code=200,
            json=lambda: {"message": {"content": '{"actions": []}'}},
        )

    monkeypatch.setattr(planner.httpx, "post", fake_post)
    assert plan("hello") == []
    assert request["url"] == "http://localhost:11434/api/chat"
    assert request["json"]["model"] == "llama3.2"


def test_legacy_api_key_and_ollama_defaults_migrate_to_openai(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HAM_PROVIDER", raising=False)
    monkeypatch.delenv("HAM_API_BASE", raising=False)
    monkeypatch.delenv("HAM_MODEL", raising=False)
    save_settings({
        "api_base": "http://localhost:11434",
        "api_key": "test-key",
        "model": "llama3.2",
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
    assert request["url"] == "https://api.openai.com/v1/chat/completions"
    assert request["json"]["model"] == "gpt-4o-mini"
    assert request["headers"]["Authorization"] == "Bearer test-key"


def test_openai_compatible_full_endpoint_is_not_duplicated(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("HAM_PROVIDER", raising=False)
    monkeypatch.setenv("HAM_API_BASE", "https://example.test/v1/chat/completions")
    monkeypatch.setenv("HAM_MODEL", "example-model")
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
    assert request["json"]["model"] == "example-model"


def test_404_error_explains_provider_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("HAM_API_BASE", "https://example.test")
    monkeypatch.setenv("HAM_MODEL", "example-model")
    monkeypatch.delenv("HAM_PROVIDER", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(
        planner.httpx,
        "post",
        lambda *_args, **_kwargs: SimpleNamespace(status_code=404, text="missing"),
    )

    try:
        plan("hello")
    except RuntimeError as error:
        assert "Check the selected provider, API address, and model name" in str(error)
    else:
        raise AssertionError("Expected endpoint error")
