# Instructions for Claude — Freedom Claude

## Mission
Build and maintain Freedom Claude: a secure, local-first gateway that routes requests to user-configured AI providers. Prioritize correctness, transparent compatibility, security and zero-cost local development.

## Non-negotiable rules
1. Never claim that Claude Web (claude.ai) can be redirected to third-party models by this project.
2. Never bypass Anthropic authentication, subscriptions, quotas, rate limits, access controls or safeguards.
3. Never hardcode, print, log, commit or expose API keys. Read secrets only from environment variables.
4. Never silently switch providers if doing so would violate a user's configured privacy, data-residency or model requirements.
5. Do not label a provider free unless its current pricing/limits have been verified. Ollama can run locally; hosted providers may change their free tiers.
6. Validate all external inputs and set request timeouts.
7. Keep provider-specific code behind adapters and write tests with mocked HTTP responses.
8. Do not add paid dependencies or services without explaining the cost and obtaining approval.
9. Keep the app bound to localhost by default. Any public deployment requires explicit security review.
10. Do not invent successful API compatibility. Document the exact protocol each integration supports.

## Development workflow
- Read README.md and docs before changing architecture.
- Keep Python 3.11+ compatibility.
- Run `pytest` after changes.
- Add tests for routing, authentication, provider errors, timeouts and fallback behavior.
- Update docs and .env.example whenever configuration changes.
- Keep changes small and explain trade-offs.

## Current architecture
- FastAPI application in `freedom_claude/`.
- Provider configuration in `config/providers.yaml`.
- Environment variables for secrets.
- OpenAI-compatible chat-completions API at `/v1/chat/completions`.
- Health endpoint at `/health`.

## Scope boundary
The current API is OpenAI-compatible. It must not be advertised as an Anthropic Messages API endpoint unless that protocol is implemented and tested separately. Claude Code integration instructions must reflect the actual supported configuration of the installed Claude Code version.
