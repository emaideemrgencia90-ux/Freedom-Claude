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

## Architecture boundary

TITAN currently orchestrates model calls only. It does not yet have permission to execute arbitrary shell commands, modify files, browse authenticated accounts, or publish content. Those capabilities require separate, narrowly scoped tools, user authorization, audit logs and tests before activation.

The deep mode uses three model calls (planner, executor and reviewer); standard uses two; quick currently uses the same safe two-stage pipeline with a shorter task prompt expected from the caller. Provider pricing, free quotas and model availability remain controlled by each provider. Billing-quota exhaustion is not bypassed by fallback.

## Next development stages

1. Conversation/session memory with explicit retention controls.
2. A tool registry with per-tool permissions and dry-run support.
3. Search and file-analysis adapters with citations.
4. Streaming responses and task progress.
5. Mobile TITAN dashboard and configurable agent profiles.
6. Integration tests against mock providers and Android/Termux smoke tests.
