from freedom_claude.config import load_config


def test_loads_repository_provider_config():
    config = load_config("config/providers.yaml")
    assert "ollama" in config.providers
    assert config.providers["ollama"].kind == "openai_compatible"
    assert config.routing.fallback
