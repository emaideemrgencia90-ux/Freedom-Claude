from freedom_claude.config import load_config


def test_loads_repository_provider_config():
    config = load_config("config/providers.yaml")
    assert "ollama" in config.providers
    assert config.providers["ollama"].kind == "openai_compatible"
    assert config.routing.fallback


def test_hosted_provider_examples_use_documented_model_aliases():
    config = load_config("config/providers.yaml")
    assert config.providers["groq"].model == "openai/gpt-oss-120b"
    assert config.providers["openrouter"].model == "openrouter/free"
    assert config.providers["groq"].enabled is False
    assert config.providers["openrouter"].enabled is False


def test_sambanova_is_configured_but_disabled_by_default():
    config = load_config("config/providers.yaml")
    provider = config.providers["sambanova"]
    assert provider.base_url == "https://api.sambanova.ai/v1"
    assert provider.api_key_env == "SAMBANOVA_API_KEY"
    assert provider.enabled is False
    assert "sambanova" in config.routing.fallback


def test_mistral_is_configured_but_disabled_by_default():
    config = load_config("config/providers.yaml")
    provider = config.providers["mistral"]
    assert provider.base_url == "https://api.mistral.ai/openai/v1"
    assert provider.api_key_env == "MISTRAL_API_KEY"
    assert provider.model == "mistral-small-latest"
    assert provider.enabled is False
    assert "mistral" in config.routing.fallback
