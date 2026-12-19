# TITAN AI

TITAN is an orchestration layer mounted inside Freedom-Claude. Freedom-Claude remains the model gateway and handles provider credentials, provider adapters, timeouts and safe fallback behavior.

## Current capabilities

- `GET /api/titan/health`: reports whether at least one provider is enabled.
- `POST /api/titan/chat`: `depth: "quick"` runs one direct response; `standard` runs planning plus execution; `deep` adds a review stage.
- Optional task context can be supplied in `context`.
- The API is protected by the same `FREEDOM_API_KEY` gateway authentication as the rest of the private API.

Example request:

```json
{
  "task": "Explain how auroras form",
  "context": "Use clear Brazilian Portuguese.",
  "depth": "deep"
}
```

Send it to `POST /api/titan/chat` with `Authorization: Bearer <FREEDOM_API_KEY>`.

## Local conversation memory

Memory is disabled by default. To opt in, send `remember: true` and a caller-generated `session_id` (8–80 letters, digits, underscores or hyphens) with a chat request. Messages are stored locally in SQLite under `data/titan_memory.sqlite3` by default, or at `TITAN_MEMORY_DB` if configured. The store keeps at most 40 messages per session. Retrieve with `GET /api/titan/memory/{session_id}` and erase with `DELETE /api/titan/memory/{session_id}`; both endpoints require the gateway key when configured. Do not put secrets or highly sensitive information in conversation memory.

## Built-in tools

- `GET /api/titan/tools`: lists available local utilities.
- `POST /api/titan/tools/calculate`: safe arithmetic parser supporting numeric values, parentheses, `+`, `-`, `*`, `/`, `//`, `%` and bounded exponentiation. It does not evaluate Python or run commands.
- `POST /api/titan/tools/text-stats`: counts characters, words, sentences and lines for text up to 20,000 characters.

All tool endpoints use the gateway authentication dependency.

## Architecture boundary

TITAN currently orchestrates model calls and exposes a small set of deterministic local utilities. It still does not have permission to execute arbitrary shell commands, modify arbitrary files, browse authenticated accounts, or publish content. It does not yet have permission to execute arbitrary shell commands, modify files, browse authenticated accounts, or publish content. Those capabilities require separate, narrowly scoped tools, user authorization, audit logs and tests before activation.

The deep mode uses three model calls (planner, executor and reviewer); standard uses two; quick uses one direct model call. Provider pricing, free quotas and model availability remain controlled by each provider. Billing-quota exhaustion is not bypassed by fallback.

## Next development stages

1. A tool registry with per-tool permissions and dry-run support.
2. Search and file-analysis adapters with citations.
3. Streaming responses and task progress.
4. Mobile TITAN dashboard and configurable agent profiles.
5. Integration tests against mock providers and Android/Termux smoke tests.
