# Freedom Claude — Project Memory

Last updated: 2026-12-19

This file is the persistent project handoff for Claude and other coding assistants. Read it before making changes. Update it whenever architecture, status, provider configuration, security behavior, or project priorities change.

## Mission

Build a reliable, mobile-first, provider-agnostic AI gateway that can be configured and operated from an Android phone. The repository is:

`emaideemrgencia90-ux/Freedom-Claude`

Default branch: `main`.

The project is a gateway and dashboard. It is not a way to bypass subscriptions, authentication, rate limits, account eligibility, or provider safeguards. It cannot redirect the official Claude Web app to other models.

## Working rules

1. Make concrete, incremental improvements; prefer a working and tested feature over adding provider names just to increase the count.
2. Inspect existing code and tests before editing. Preserve working behavior and avoid unrelated rewrites.
3. After every change, run the relevant tests and check GitHub Actions. Never claim a test passed unless its successful result is visible.
4. Keep API keys, gateway secrets, account IDs, and real `.env` files out of Git. Update only `.env.example` with empty placeholders.
5. Never enable a hosted provider by default. The user must supply their own authorized credentials and check current terms, eligibility, limits, and pricing.
6. Do not imply free access, unlimited usage, guaranteed token capacity, or pooled quotas. Routing requests across providers does not combine their quotas.
7. Keep setup mobile-first and explain Android steps simply. Do not assume the user has a PC.
8. Never advise bypassing provider age checks, billing controls, authentication, or terms. Payment/account setup may require a parent or guardian.
9. Do not claim external provider connectivity was tested unless an authorized live API test was actually performed. Unit tests only validate local code/configuration.
10. Avoid silently rerouting explicitly selected providers. If fallback can send prompt content to another provider, document that clearly.

## Current architecture

- FastAPI application: `freedom_claude/main.py`
- Provider configuration: `config/providers.yaml`
- Provider HTTP integration: `freedom_claude/providers.py`
- Gateway authentication: `freedom_claude/security.py`
- Mobile dashboard: `dashboard/index.html`
- Android instructions: `docs/android.md`
- Configuration documentation: `docs/configuration.md`
- Tests: `tests/`
- CI workflow: `.github/workflows/tests.yml`

The gateway exposes:
- `GET /health`
- `GET /api/providers`
- `GET /api/providers/{provider_id}/models` (fetches the provider's OpenAI-compatible model catalog)
- `GET /api/providers/{provider_id}/diagnostics` (checks provider catalog access and returns sanitized status categories without sending a chat prompt)
- `POST /api/providers/{provider_id}/enabled`
- `GET /v1/models`
- `POST /v1/chat/completions`

The current API supports OpenAI-compatible, non-streaming chat completions, per-provider model discovery, and dynamic provider-prefixed model catalogs at `GET /v1/models`. In automatic mode (`model: "auto"` or omitted), it tries a provider's configured model, then up to `FREEDOM_MAX_MODEL_ATTEMPTS` discovered alternatives after temporary/model-specific failures. Billing quota exhaustion and payment-required responses stop routing rather than switching providers. Streaming is not implemented. The gateway is not an Anthropic Messages API implementation.

## Provider inventory

All hosted providers are disabled by default. Ollama is also now disabled by default because it requires a separately installed runtime.

| Provider ID | Base URL | Default model | Credential environment variable | Default |
|---|---|---|---|---|
| ollama | http://127.0.0.1:11434/v1 | llama3.2 | OLLAMA_API_KEY (optional) | disabled |
| groq | https://api.groq.com/openai/v1 | openai/gpt-oss-120b | GROQ_API_KEY | disabled |
| openrouter | https://openrouter.ai/api/v1 | openrouter/free | OPENROUTER_API_KEY | disabled |
| sambanova | https://api.sambanova.ai/v1 | Meta-Llama-3.3-70B-Instruct | SAMBANOVA_API_KEY | disabled |
| mistral | https://api.mistral.ai/openai/v1 | mistral-small-latest | MISTRAL_API_KEY | disabled |
| cloudflare | https://api.cloudflare.com/client/v4/accounts/${CLOUDFLARE_ACCOUNT_ID}/ai/v1 | @cf/meta/llama-3.3-70b-instruct-fp8-fast | CLOUDFLARE_API_TOKEN | disabled |
| cohere | https://api.cohere.ai/compatibility/v1 | command-a-plus-05-2026 | COHERE_API_KEY | disabled |

Provider model IDs and free-tier terms can change. Verify each against the provider's current official documentation before claiming it works or is free. Cohere's configured model is an example and must be checked for current availability.

## Security and data handling

- `FREEDOM_API_KEY` protects gateway endpoints when configured. It is separate from provider API keys.
- Provider keys entered in the dashboard are stored in that browser's localStorage and sent to the local gateway when making requests. They are not committed to Git. Warn users not to use this on shared devices.
- The server-side Cloudflare Account ID belongs in the server environment, not in the repository or a public dashboard.
- Bind to localhost for local Android use. Do not expose the service publicly without a security review, TLS, authentication, rate limiting, and monitoring.
- Hosted fallback providers may receive prompts and conversation context. Make this clear to users.
- Ollama requires its own runtime and local model download. Do not assume it is installed, and do not recommend running it on a low-memory Android phone as if it were practical.

## Android usage

The intended no-PC route uses Termux on Android:
1. Install Termux from its official F-Droid or GitHub distribution.
2. Install Python and Git.
3. Clone this repository and install requirements.
4. Set a strong, unique `FREEDOM_API_KEY` in the local Termux environment.
5. Start Uvicorn bound to `127.0.0.1`.
6. Open the dashboard at `http://127.0.0.1:8000/` in the phone browser.

Do not put real secrets in GitHub files or screenshots.

## Recent completed work

- Added Cloudflare Workers AI configuration with server-side Account ID environment expansion and tests for missing variables.
- Added Cohere as an optional OpenAI-compatible provider, with configuration, documentation, environment placeholder, dashboard selection, and a config test.
- Updated the mobile dashboard selector to include all seven configured providers and aligned default Groq/OpenRouter model values with the server config.
- Disabled Ollama by default and updated the Android documentation and tests to reflect that it requires a separate runtime.
- Added this persistent project memory file.
- Added provider model discovery to the backend and a mobile dashboard button to retrieve model IDs.
- Corrected the provider catalog so Ollama is shown as not requiring an API key.
- Expanded API/provider tests for key forwarding, routing fallback, disabled providers, and model discovery.
- Replaced deprecated Starlette `TestClient` use in tests with HTTPX `ASGITransport` to remove its deprecation warning.
- Added automatic model fallback: fetch each enabled provider's `/models` catalog after a temporary/model-specific failure and try alternate IDs (default maximum 10 per provider; configurable 1-50).
- Added provider-prefixed IDs to `/v1/models`, such as `groq/model-id`, and routing of those IDs to the selected provider/model.
- Added a mobile dashboard action to test automatic model selection; automatic mode uses server-side provider environment keys, while per-provider browser keys remain for manual tests.
- Classified temporary HTTP/model errors separately from billing/quota exhaustion; HTTP 402 and known exhausted-credit/spend codes stop fallback.
- Tightened rate-limit behavior: generic HTTP 429 no longer triggers retries against other models on the same provider, because the limit may be account-wide. The gateway may continue to the next independently enabled provider; same-provider model rotation on 429 is allowed only for explicit model-specific error codes. Model-not-found and temporary server/network failures can still trigger model alternatives.

## CI status at handoff

- Baseline commit `40cd503cb617f1cece063e2a7cae2cea2faa35cf`: run #77 passed with 44 tests.
- Model-rotation commit `9fc5ada17400d0cce8b3027da549861743c19904`: run #90 passed (48 tests).
- Documentation/configuration run #93 on commit `dc1ff9621d09369378bef3e5855514d03127d7f3`: completed successfully with 48 tests.
- Commits `cb68a968e12db64f3bda7eea39289d7c257edded` and `d24b9f5107925f0a4e1a66e6e6cd963e85b47c62` add HTTP 402/terminal-quota classification and two tests.
- GitHub Actions run #95 on `d24b9f5107925f0a4e1a66e6e6cd963e85b47c62` passed: 50 tests, 0 failures.
- Rate-limit safety fix commits: `1477d15a2d9d49590a876b2524153f897ffe0c60`, `654cd570326b51fa7d6f19703a936f2ca0d573c9`, and `a6c8179044013d656b0e4c33f51de90ff0a96650`. GitHub Actions run #100 was queued/in progress at the time this memory update was prepared; do not claim it passed until checked.

## Next priorities

1. Verify GitHub Actions for the provider-diagnostics branch and merge only after all tests pass.
2. Verify provider endpoints and model IDs against official documentation; no provider has been live-tested without authorized credentials.
3. Decide whether a full Anthropic Messages API adapter is in scope; it requires protocol coverage and dedicated compatibility tests, not a superficial route alias.
4. Complete a hands-on Android browser/PWA check with the user, especially the installed Termux Python/ABI combination.

## Definition of done

A provider is not "tested" merely because it appears in YAML or the dashboard. Distinguish:
- configured: present in server configuration;
- locally tested: covered by automated tests;
- live tested: successfully called with authorized credentials against the real provider.

Report these states separately.


## Provider compatibility and rate-limit hardening (2026-12-16)
- Verified Cohere's configured model ID `command-a-plus-05-2026` against Cohere's official model catalog; it is listed as Live and supports Chat.
- Updated Cloudflare Workers AI example from deprecated `@cf/meta/llama-3.1-8b-instruct` to `@cf/meta/llama-3.3-70b-instruct-fp8-fast`; documented that live availability and pricing must still be checked.
- Tightened automatic routing: generic HTTP 429 now stops routing entirely, since it may be an account/provider-wide limit. Only explicitly model-specific 429 codes can trigger same-provider model alternatives. Non-fallback errors now break the provider loop rather than silently continuing to another provider.
- Added regression test `test_generic_429_does_not_rotate_models_or_providers`.
- GitHub Actions run #106 on commit `fdb9bb78204b0a4cead0e4dcc461b311ef7341e8` passed: 51 tests, 0 failures. Earlier intermediate runs #103 and #104 failed on the new regression expectation before the routing-loop fix; the final run #106 passed.
- Official references checked: Cohere model catalog; Groq supported models page; OpenRouter free-model router; Mistral model catalog; Cloudflare Workers AI model catalog and deprecation notes. Provider live API requests have not been tested because no real API credentials were supplied.


## Android launch preparation (2026-12-16)
- Reviewed `docs/android.md`, `requirements.txt`, FastAPI routes, and dashboard controls.
- Confirmed the dashboard has a server health check, provider enable/disable controls, model discovery, manual provider test, and automatic-mode test.
- Updated `docs/android.md` with clearer Termux commands for Android: install Python/Git, clone once, install requirements, generate a random local gateway key, start Uvicorn bound to 127.0.0.1, and open the local dashboard.
- Documentation commit: `b579a32202d3225b0e177d8f96d5986bcf20501d`.
- Not yet run on the user's physical Galaxy A01. No provider API keys were supplied, and no live provider request was performed. The next step requires the user to run the local Termux commands on the phone; never request API keys in chat.
