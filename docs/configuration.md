# Configuration

Edit `config/providers.yaml` to enable providers and choose model IDs. Provider names, model IDs, endpoint URLs and free-tier policies can change; verify them with the provider's official documentation.

## Credentials

Copy `.env.example` to `.env` and fill in only the keys for providers you use. At startup, the gateway automatically loads `.env` from the repository root; restart the server after changing it. Variables already exported in the shell take precedence over `.env`. The gateway reads the variable named by each provider's `api_key_env`. Never commit `.env`.

Ollama commonly runs locally without a hosted API key. Install and run Ollama separately, download a model using Ollama's own interface, and confirm that its OpenAI-compatible endpoint is available at the configured URL.

## Configured hosted providers

- **Groq** uses the OpenAI-compatible endpoint `https://api.groq.com/openai/v1`. The example model is `openai/gpt-oss-120b`; confirm current model availability and your account's limits in the [official Groq docs](https://console.groq.com/docs/openai) and [rate-limit reference](https://console.groq.com/docs/rate-limits).
- **OpenRouter** uses `https://openrouter.ai/api/v1`. The example model `openrouter/free` asks OpenRouter to select an available free model. Free-model requests are rate-limited; the provider currently documents a 20 requests/minute and 50 requests/day limit for `:free` models. See the [official free-model guide](https://openrouter.ai/collections/free-models/).
- **SambaNova Cloud** uses the OpenAI-compatible endpoint `https://api.sambanova.ai/v1`. The example model ID is a starting configuration only; verify the exact model ID and availability in your SambaNova console and official [integration guide](https://docs.sambanova.ai/docs/en/integrations/vscode). Do not assume the service is free: its plan page describes pay-as-you-go credits and asks users to add a payment method before using credits. Review current billing terms before enabling it.
- **Mistral** exposes an OpenAI-compatible Chat Completions endpoint at `https://api.mistral.ai/openai/v1`; the example model is `mistral-small-latest`. API access has separate billing and plan conditions; do not assume the consumer chat plan includes free API calls. Check the [official compatibility guide](https://docs.mistral.ai/inference/conversations/chat-completion) and [API pricing](https://docs.mistral.ai/inference/pricing) before enabling it.
- **Cloudflare Workers AI** supports OpenAI-compatible Chat Completions at an account-specific URL. The project now expands `${CLOUDFLARE_ACCOUNT_ID}` from the server environment; set both `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN`. The example model is `@cf/meta/llama-3.3-70b-instruct-fp8-fast`. The previous `@cf/meta/llama-3.1-8b-instruct` model was deprecated; verify availability and pricing in the live catalog. Cloudflare documents a free allocation of 10,000 Neurons/day on Workers Free; usage beyond that requires a paid plan, and some models require paid billing. See the [official compatibility guide](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/) and [pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/).

Hosted providers are disabled by default. Add your own credentials in the mobile dashboard or local `.env` before enabling them. Cloudflare additionally needs the account ID in the server environment. A free allocation is limited, not unlimited or guaranteed. Check current terms and account usage before use.

## Multi-provider routing

The gateway rotates the first-choice provider between requests using round-robin routing. In automatic mode (`model: "auto"` or no model), it tries each enabled provider's configured model first. If that fails with a temporary rate limit, temporary outage, or model-specific error, it fetches that provider's `/models` catalog and tries up to `FREEDOM_MAX_MODEL_ATTEMPTS` other model IDs (default 10, maximum 50) before moving to the next provider. Disabled providers are skipped. `GET /v1/models` exposes provider-prefixed IDs such as `groq/openai/gpt-oss-120b`; sending one selects that exact provider/model. An explicit `X-Provider-ID` selection is never silently changed.

**Important quota boundary:** temporary throttling and model overload can trigger fallback. An exhausted billing/credit quota or spend cap stops the request; the gateway does not switch providers to evade a provider's billing limits. The gateway does not combine provider quotas. The model catalog can include IDs that are not chat-capable; the gateway will skip models that return model/endpoint errors.

Round-robin and model fallback distribute requests; they do **not** merge provider token quotas, guarantee a monthly token amount, or make a free tier unlimited. Each provider enforces its own limits, rate limits and model context window. A successful response from one provider may still be subject to that provider's own quota.

Fallback can send prompts to another provider. Do not enable hosted fallbacks for confidential data unless you understand and accept each provider's data-handling terms. The public provider catalog intentionally omits internal base URLs.


### Cohere

Cohere is configured through its official OpenAI-compatible Compatibility API at `https://api.cohere.ai/compatibility/v1`. The example model is `command-a-plus-05-2026`; verify current model availability and pricing before use. Add `COHERE_API_KEY` to the server environment or enter the provider key in the mobile dashboard. It is disabled by default. This configuration does not imply a free quota.
