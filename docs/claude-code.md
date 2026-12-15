# Claude Code integration

Claude Code's provider configuration and supported environment variables can vary by release. Consult Anthropic's current Claude Code documentation before configuring a custom endpoint.

**Important:** the current Freedom Claude server exposes an OpenAI-compatible `/v1/chat/completions` route. It does **not** implement Anthropic's Messages API at `/v1/messages`. Therefore, do not point Claude Code's Anthropic base URL at this gateway and expect it to work.

To use this gateway, use a client or integration that explicitly supports OpenAI-compatible endpoints, and configure its base URL as `http://127.0.0.1:8000/v1`. If a future release adds Claude Code support, it must implement and test the exact protocol required by the installed Claude Code version, without bypassing Anthropic controls.
