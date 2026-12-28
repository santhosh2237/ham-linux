from ham_linux.desktop import _migrate_provider_settings
from ham_linux.planner import PROVIDER_PRESETS


def test_old_saved_key_and_ollama_defaults_migrate_to_openai():
    settings = _migrate_provider_settings({
        "api_base": PROVIDER_PRESETS["Ollama"][0],
        "model": PROVIDER_PRESETS["Ollama"][1],
        "api_key": "saved-secret",
    })

    assert settings["provider"] == "OpenAI"
    assert settings["api_base"] == PROVIDER_PRESETS["OpenAI"][0]
    assert settings["model"] == PROVIDER_PRESETS["OpenAI"][1]
    assert settings["api_key"] == "saved-secret"


def test_old_ollama_settings_without_key_stay_ollama():
    settings = _migrate_provider_settings({
        "api_base": PROVIDER_PRESETS["Ollama"][0],
        "model": PROVIDER_PRESETS["Ollama"][1],
    })

    assert settings["provider"] == "Ollama"
    assert "api_key" not in settings


def test_custom_settings_keep_api_address_and_model():
    settings = _migrate_provider_settings({
        "provider": "Custom",
        "api_base": "https://models.example.test/v1",
        "model": "my-model",
        "api_key": "saved-secret",
    })

    assert settings["provider"] == "Custom"
    assert settings["api_base"] == "https://models.example.test/v1"
    assert settings["model"] == "my-model"
