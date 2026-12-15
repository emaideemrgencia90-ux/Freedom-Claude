# Configuration

Edit `config/providers.yaml` to enable providers and choose model IDs. Provider names, model IDs, endpoint URLs and free-tier policies can change; verify them with the provider's official documentation.

## Credentials

Copy `.env.example` to `.env` and fill in only the keys for providers you use. The gateway reads the variable named by each provider's `api_key_env`. Never commit `.env`.

Ollama commonly runs locally without a hosted API key. Install and run Ollama separately, download a model using Ollama's own interface, and confirm that its OpenAI-compatible endpoint is available at the configured URL.

## Routing and fallback

The gateway tries `DEFAULT_PROVIDER` first, followed by the IDs in `routing.fallback`. Disabled providers are skipped. A provider failure may move the request to the next configured provider.

Fallback can send prompts to another provider. Do not enable hosted fallbacks for confidential data unless you understand and accept each provider's data-handling terms.
