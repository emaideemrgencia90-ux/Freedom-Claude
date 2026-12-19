# Freedom Claude

**A local-first, provider-agnostic AI gateway for compatible AI clients.**

Freedom Claude centralizes model-provider configuration, request distribution, health checks and fallback behavior. It is designed to make switching between providers easier without pretending that Claude's official web app can be redirected to third-party models.

## What it does

- Exposes a small HTTP gateway.
- Supports OpenAI-compatible chat-completions providers through configurable endpoints.
- Supports Ollama when its OpenAI-compatible endpoint is enabled.
- Keeps provider keys in environment variables, never in Git.
- Provides health and model-list endpoints.
- Discovers all model IDs exposed by enabled providers and publishes provider-prefixed IDs at `GET /v1/models`.
- In automatic mode (`model: "auto"` or no model), tries the configured model first, then up to 10 discovered alternatives after temporary/model-specific errors.
- Stops automatic routing when the provider reports an exhausted billing quota; it does not hop providers to evade billing limits.
- Includes a mobile dashboard and automated tests.

## Important compatibility boundary

- **Claude Code:** use only integration methods supported by the installed Claude Code version and the selected provider. This project does not bypass Anthropic authentication, subscriptions, usage limits or safeguards. The gateway exposes an OpenAI-compatible API; it is not automatically an Anthropic Messages API replacement. See [Claude Code integration](docs/claude-code.md).
- **Claude Web:** the official claude.ai website cannot be transparently switched to Groq, OpenRouter, Ollama or another provider through this repository. See [Claude Web](docs/claude-web.md).

## Capacity: what "3x" can and cannot mean

The project can distribute requests across multiple independently configured providers. It cannot create tokens, combine separate provider quotas into one guaranteed allowance, or promise 22.2 billion tokens per month. Actual throughput depends on the accounts, model limits, rate limits, billing policies and availability of each provider. A provider's free tier can change at any time.

Automatic routing rotates enabled providers and model alternatives only for temporary/model-specific failures. Billing quota exhaustion stops the request. Explicit provider selection is respected and never silently rerouted. See [configuration](docs/configuration.md).

## TITAN AI orchestration

TITAN is an orchestration layer built into this gateway. It provides quick, standard (plan + execute), and deep (plan + execute + review) task modes through the authenticated `/api/titan/chat` endpoint. See [TITAN documentation](docs/titan.md).

## Mobile dashboard

The app serves a responsive dashboard at the root URL. After starting the server, open `http://127.0.0.1:8000/` on the same device. Provider keys entered in the dashboard are stored in that browser's local storage and sent to the gateway only when a request is made; they are not written to the repository or server config. Do not use this storage on shared devices. If `FREEDOM_API_KEY` is enabled, enter the same value in the dashboard's **Gateway key** field.

See [Android setup](docs/android.md).

## Quick start

Requires Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn freedom_claude.main:app --host 127.0.0.1 --port 8000
```

## Configuration

Set provider credentials as environment variables. Never paste API keys into source files or commit a real `.env`.

- `FREEDOM_API_KEY`: optional key clients must send as Bearer token. The app automatically loads `.env` from the repository root at startup; restart the server after changing it. The shell environment takes precedence over `.env`.
- `DEFAULT_PROVIDER`: initial provider preference; round-robin rotates it with the fallback list.
- Provider-specific keys are listed in `.env.example`.

## API

- `GET /health` — gateway status.
- `GET /v1/models` — dynamically discovered, provider-prefixed model IDs.
- `GET /api/providers/{provider_id}/models` — discover model IDs exposed by an enabled provider (requires that provider's key when applicable).
- `GET /api/providers/{provider_id}/diagnostics` — check provider access using only its `/models` catalog endpoint; returns a safe status and does not send a chat prompt.
- `POST /v1/chat/completions` — OpenAI-compatible chat completions.
- `GET /api/titan/health` — TITAN status and enabled providers.
- `POST /api/titan/chat` — TITAN quick, standard and deep orchestration.
- `GET /api/titan/memory/{session_id}` / `DELETE` — opt-in local conversation memory controls.
- `GET /api/titan/tools` and `POST /api/titan/tools/*` — safe built-in utilities.

## Security

Keep the app bound to localhost unless you have authentication, TLS, rate limiting and monitoring. Hosted fallback providers may receive the prompt and its context.

## License

No license has been selected yet. Until one is added, normal copyright applies.
