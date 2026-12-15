# Configuration

Edit `config/providers.yaml` to enable providers and choose model IDs. Provider names, model IDs, endpoint URLs and free-tier policies can change; verify them with the provider's official documentation.

## Credentials

Copy `.env.example` to `.env` and fill in only the keys for providers you use. The gateway reads the variable named by each provider's `api_key_env`. Never commit `.env`.

Ollama commonly runs locally without a hosted API key. Install and run Ollama separately, download a model using Ollama's own interface, and confirm that its OpenAI-compatible endpoint is available at the configured URL.

## Configured hosted providers

- **Groq** uses the OpenAI-compatible endpoint `https://api.groq.com/openai/v1`. The example model is `openai/gpt-oss-120b`; confirm current model availability and your account's limits in the [official Groq docs](https://console.groq.com/docs/openai) and [rate-limit reference](https://console.groq.com/docs/rate-limits).
- **OpenRouter** uses `https://openrouter.ai/api/v1`. The example model `openrouter/free` asks OpenRouter to select an available free model. Free-model requests are rate-limited; the provider currently documents a 20 requests/minute and 50 requests/day limit for `:free` models. See the [official free-model guide](https://openrouter.ai/collections/free-models/).
- **SambaNova Cloud** uses the OpenAI-compatible endpoint `https://api.sambanova.ai/v1`. The example model ID is a starting configuration only; verify the exact model ID and availability in your SambaNova console and official [integration guide](https://docs.sambanova.ai/docs/en/integrations/vscode). Do not assume the service is free: its plan page describes pay-as-you-go credits and asks users to add a payment method before using credits. Review current billing terms before enabling it.
- **Mistral** exposes an OpenAI-compatible Chat Completions endpoint at `https://api.mistral.ai/openai/v1`; the example model is `mistral-small-latest`. The endpoint is documented as a public preview. API access requires a Mistral Studio account and its API billing setup; do not assume the free chat plan includes free API calls. Check the [official compatibility guide](https://docs.mistral.ai/inference/conversations/chat-completion) and [API pricing](https://docs.mistral.ai/inference/pricing) before enabling it.

Hosted providers are disabled by default. Add your own key in the mobile dashboard or local environment before enabling them. A free model or tier is not unlimited, guaranteed, or necessarily suitable for production. Check the provider's current terms and account dashboard before use.

## Multi-provider routing

The gateway rotates the first-choice provider between requests using round-robin routing, then falls back through the remaining IDs in `routing.fallback` if a provider returns an error. Disabled providers are skipped. An explicit `X-Provider-ID` selection is never silently changed.

Round-robin distributes requests; it does **not** merge provider token quotas, guarantee a monthly token amount, or make a free tier unlimited. Each provider enforces its own limits, rate limits and model context window. A successful response from one provider may still be subject to that provider's own quota.

Fallback can send prompts to another provider. Do not enable hosted fallbacks for confidential data unless you understand and accept each provider's data-handling terms. The public provider catalog intentionally omits internal base URLs.
