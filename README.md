# Freedom Claude

**A local-first, provider-agnostic AI gateway for Claude Code and other compatible clients.**

Freedom Claude centralizes model-provider configuration, routing, health checks and fallback behavior. It is designed to make switching between providers easier without pretending that Claude's official web app can be redirected to third-party models.

## What it does

- Exposes a small HTTP gateway.
- Supports OpenAI-compatible chat-completions providers (for example, Groq and OpenRouter) through configurable endpoints.
- Supports Ollama when its OpenAI-compatible endpoint is enabled.
- Keeps provider keys in environment variables, never in Git.
- Provides health and model-list endpoints.
- Makes provider selection explicit and supports a safe fallback policy.
- Includes tests and a Docker-friendly layout.

## Important compatibility boundary

- **Claude Code:** use only integration methods supported by the installed Claude Code version and the selected provider. This project does not bypass Anthropic authentication, subscriptions, usage limits or safeguards. The initial gateway exposes an OpenAI-compatible API; it is not automatically an Anthropic Messages API replacement. See [Claude Code integration](docs/claude-code.md).
- **Claude Web:** the official claude.ai website cannot be transparently switched to Groq, OpenRouter, Ollama or another provider through this repository. Use Claude Web normally, under Anthropic's official terms. See [Claude Web](docs/claude-web.md).

## Mobile dashboard

The app serves a responsive dashboard at the root URL. After starting the server, open `http://127.0.0.1:8000/` on the same device. The dashboard can be installed from the browser menu when supported. Provider keys entered in the dashboard are stored in that browser's local storage and sent to the gateway only when a request is made; they are not written to the repository or server config. Do not use this storage on shared devices. If `FREEDOM_API_KEY` is enabled, enter the same value in the dashboard's **Gateway key** field; it is sent as a Bearer token to protected endpoints.

See [Android setup](docs/android.md).

## Quick start

Requires Python 3.11+.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
uvicorn freedom_claude.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/health`.

## Configuration

Set provider credentials as environment variables. Never paste API keys into source files or commit a real `.env`.

- `FREEDOM_API_KEY`: optional key clients must send as Bearer token.
- `DEFAULT_PROVIDER`: provider ID from `config/providers.yaml`.
- Provider-specific keys are listed in `.env.example`.

See [configuration](docs/configuration.md).

## API

- `GET /health` — gateway status.
- `GET /v1/models` — configured model IDs.
- `POST /v1/chat/completions` — OpenAI-compatible chat completions.

## Project status

This is the initial foundation. Provider adapters and the client integration should be validated against each provider's current API and terms before production use. Do not expose the gateway directly to the public internet without authentication, TLS, rate limiting and monitoring.

## License

No license has been selected yet. Until one is added, normal copyright applies.
