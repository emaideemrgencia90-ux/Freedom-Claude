from freedom_claude.config import ProviderConfig, load_config
from freedom_claude.providers import ProviderError, resolve_base_url


def test_loads_repository_provider_config():
    config = load_config("config/providers.yaml")
    assert "ollama" in config.providers
    assert config.providers["ollama"].enabled is False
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


def test_cloudflare_is_configured_but_disabled_by_default():
    config = load_config("config/providers.yaml")
    provider = config.providers["cloudflare"]
    assert provider.base_url.endswith("${CLOUDFLARE_ACCOUNT_ID}/ai/v1")
    assert provider.api_key_env == "CLOUDFLARE_API_TOKEN"
    assert provider.model == "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    assert provider.enabled is False
    assert "cloudflare" in config.routing.fallback


def test_provider_url_expands_environment_variables(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "account-123")
    provider = ProviderConfig(
        base_url="https://api.cloudflare.com/client/v4/accounts/${CLOUDFLARE_ACCOUNT_ID}/ai/v1",
        api_key_env="CLOUDFLARE_API_TOKEN",
        model="test-model",
    )
    assert resolve_base_url(provider) == "https://api.cloudflare.com/client/v4/accounts/account-123/ai/v1"


def test_provider_url_rejects_missing_environment_variables(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    provider = ProviderConfig(
        base_url="https://example.com/accounts/${CLOUDFLARE_ACCOUNT_ID}/v1",
        model="test-model",
    )
    try:
        resolve_base_url(provider)
    except ProviderError as exc:
        assert "environment variable" in str(exc)
    else:
        raise AssertionError("Expected missing URL environment variable to be rejected")


def test_cohere_is_configured_but_disabled_by_default():
    config = load_config("config/providers.yaml")
    provider = config.providers["cohere"]
    assert provider.base_url == "https://api.cohere.ai/compatibility/v1"
    assert provider.api_key_env == "COHERE_API_KEY"
    assert provider.model == "command-a-plus-05-2026"
    assert provider.enabled is False
    assert "cohere" in config.routing.fallback
