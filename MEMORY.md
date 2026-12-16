# Freedom Claude — Project Memory

Last updated: 2026-12-16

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
- `POST /api/providers/{provider_id}/enabled`
- `GET /v1/models`
- `POST /v1/chat/completions`

The current API supports OpenAI-compatible, non-streaming chat completions and per-provider model discovery through `GET /api/providers/{provider_id}/models`. Streaming is not implemented. The gateway is not an Anthropic Messages API implementation.

## Provider inventory

All hosted providers are disabled by default. Ollama is also now disabled by default because it requires a separately installed runtime.

| Provider ID | Base URL | Default model | Credential environment variable | Default |
|---|---|---|---|---|
| ollama | http://127.0.0.1:11434/v1 | llama3.2 | OLLAMA_API_KEY (optional) | disabled |
| groq | https://api.groq.com/openai/v1 | openai/gpt-oss-120b | GROQ_API_KEY | disabled |
| openrouter | https://openrouter.ai/api/v1 | openrouter/free | OPENROUTER_API_KEY | disabled |
| sambanova | https://api.sambanova.ai/v1 | Meta-Llama-3.3-70B-Instruct | SAMBANOVA_API_KEY | disabled |
| mistral | https://api.mistral.ai/openai/v1 | mistral-small-latest | MISTRAL_API_KEY | disabled |
| cloudflare | https://api.cloudflare.com/client/v4/accounts/${CLOUDFLARE_ACCOUNT_ID}/ai/v1 | @cf/meta/llama-3.1-8b-instruct | CLOUDFLARE_API_TOKEN | disabled |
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

## CI status at handoff

- Earlier baseline commit `ba429b2bf23ca265ce19879bbe1aabb74a88dae9` passed 24 tests.
- The expanded test run for commit `4c8547f28dec2b856c571865ac90ae63b815c41e` exposed three test failures; the failures were in a wrong expected model ID, a missing fake HTTP GET method, and shared round-robin state in a test.
- Those three issues have been corrected in subsequent commits. The latest commit is `40cd503cb617f1cece063e2a7cae2cea2faa35cf`; CI has not yet returned a run for it. Do not claim the expanded suite passes until a successful run is visible.

## Next priorities

1. Re-check GitHub Actions for the latest commit and inspect any remaining failures.
2. Add a real provider connection diagnostic and distinguish invalid credentials, unavailable models, rate limits, and network errors without leaking secrets.
3. Verify provider endpoints and model IDs against official documentation; no provider has been live-tested without authorized credentials.
4. Decide whether a full Anthropic Messages API adapter is in scope; it requires protocol coverage and dedicated compatibility tests, not a superficial route alias.
5. Complete a hands-on Android browser/PWA check with the user.

## Definition of done

A provider is not "tested" merely because it appears in YAML or the dashboard. Distinguish:
- configured: present in server configuration;
- locally tested: covered by automated tests;
- live tested: successfully called with authorized credentials against the real provider.

Report these states separately.
