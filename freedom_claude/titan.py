from __future__ import annotations

import os
import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .config import load_config
from .providers import ProviderError, chat_completion
from .security import require_client_key
from .titan_memory import add_turn, clear_messages, get_messages
from .titan_tools import ToolInputError, calculate, text_stats

router = APIRouter(prefix="/api/titan", tags=["TITAN AI"])


class TitanToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expression: str = Field(min_length=1, max_length=200)


class TitanTextStatsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=20000)


class TitanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: str = Field(min_length=1, max_length=12000)
    context: str = Field(default="", max_length=12000)
    depth: Literal["quick", "standard", "deep"] = "standard"
    session_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{8,80}$")
    remember: bool = False


def _provider_order() -> list[str]:
    config = load_config()
    preferred = os.getenv("DEFAULT_PROVIDER", "").strip()
    candidates = ([preferred] if preferred else []) + config.routing.fallback
    if not candidates:
        candidates = list(config.providers)
    return list(dict.fromkeys(candidates))


async def _model_call(messages: list[dict[str, str]]) -> tuple[str, str, str]:
    """Use Freedom-Claude's configured providers; never bypass quota or explicit policy."""
    config = load_config()
    last_error: ProviderError | None = None

    for provider_id in _provider_order():
        provider = config.providers.get(provider_id)
        if provider is None or not provider.enabled:
            continue
        try:
            result = await chat_completion(
                provider_id,
                provider,
                {
                    "messages": messages,
                    "temperature": 0.3,
                    "max_tokens": 4096,
                },
            )
            content = result.get("choices", [{}])[0].get("message", {}).get("content")
            if not isinstance(content, str) or not content.strip():
                raise ProviderError(f"{provider_id} returned an empty response")
            return content.strip(), provider_id, provider.model
        except ProviderError as exc:
            last_error = exc
            # Billing exhaustion, invalid credentials and policy/configuration
            # failures must not trigger another provider.
            if exc.quota_exhausted or not exc.safe_to_fallback:
                break

    if last_error:
        raise HTTPException(status_code=503, detail=f"TITAN could not reach an available model: {last_error}") from last_error
    raise HTTPException(status_code=503, detail="No enabled provider is available. Enable and configure a provider in Freedom-Claude.")


@router.get("/health", dependencies=[Depends(require_client_key)])
async def titan_health() -> dict[str, Any]:
    config = load_config()
    enabled = [
        provider_id for provider_id, provider in config.providers.items()
        if provider.enabled
    ]
    return {
        "name": "TITAN AI",
        "status": "ready" if enabled else "waiting_for_provider",
        "engine": "Freedom-Claude",
        "enabled_providers": enabled,
        "modes": ["quick", "standard", "deep"],
    }


@router.post("/chat", dependencies=[Depends(require_client_key)])
async def titan_chat(request: TitanRequest) -> dict[str, Any]:
    task = request.task.strip()
    if not task:
        raise HTTPException(status_code=422, detail="Task cannot be blank")

    context = request.context.strip()
    if request.remember and not request.session_id:
        raise HTTPException(status_code=422, detail="session_id is required when remember=true")
    prior_messages = get_messages(request.session_id) if request.remember and request.session_id else []
    memory_block = "\n\nPrevious conversation (user-approved memory):\n" + "\n".join(
        f"{item['role']}: {item['content']}" for item in prior_messages
    ) if prior_messages else ""
    user_memory_content = task + (f"\nAdditional user context:\n{context}" if context else "")
    context_block = (f"\nAdditional user context:\n{context}" if context else "") + memory_block

    planner_prompt = (
        "You are TITAN, a careful AI task orchestrator. Create a concise, practical "
        "execution plan for the user's task. Identify assumptions and missing facts. "
        "Do not claim to have used tools or verified facts. Return only the plan."
    )
    if request.depth == "quick":
        answer, answer_provider, answer_model = await _model_call([
            {"role": "system", "content": "You are TITAN, a precise and helpful AI assistant. Solve the user's task directly. Be clear about uncertainty and never claim actions you did not perform."},
            {"role": "user", "content": task + context_block},
        ])
        if request.remember and request.session_id:
            add_turn(request.session_id, user_memory_content, answer)
        return {
            "assistant": "TITAN AI",
            "engine": "Freedom-Claude",
            "depth": "quick",
            "plan": None,
            "answer": answer,
            "reviewed": False,
            "providers": {"planner": None, "executor": answer_provider, "reviewer": None},
            "models": {"planner": None, "executor": answer_model, "reviewer": None},
        }

    plan, plan_provider, plan_model = await _model_call([
        {"role": "system", "content": planner_prompt},
        {"role": "user", "content": task + context_block},
    ])

    executor_prompt = (
        "You are TITAN, executing a task using the supplied plan. Follow the plan, "
        "answer the user directly, distinguish verified facts from assumptions, "
        "and state clearly when external tools or live data would be required. "
        "Never invent completed actions.\n\nExecution plan:\n" + plan
    )
    answer, answer_provider, answer_model = await _model_call([
        {"role": "system", "content": executor_prompt},
        {"role": "user", "content": task + context_block},
    ])

    executor_provider = answer_provider
    executor_model = answer_model
    reviewed = False
    review_provider = None
    review_model = None
    if request.depth == "deep":
        reviewer_prompt = (
            "You are TITAN's quality reviewer. Check the draft for factual overclaims, "
            "missing requirements, contradictions and unclear wording. Correct the "
            "draft directly. Do not claim external verification. Return the improved answer."
        )
        answer, review_provider, review_model = await _model_call([
            {"role": "system", "content": reviewer_prompt},
            {"role": "user", "content": f"Task:\n{task}\n\nDraft answer:\n{answer}"},
        ])
        reviewed = True

    if request.remember and request.session_id:
        add_turn(request.session_id, task + context_block, answer)

    return {
        "assistant": "TITAN AI",
        "engine": "Freedom-Claude",
        "depth": request.depth,
        "plan": plan,
        "answer": answer,
        "reviewed": reviewed,
        "providers": {
            "planner": plan_provider,
            "executor": executor_provider,
            "reviewer": review_provider,
        },
        "models": {
            "planner": plan_model,
            "executor": executor_model,
            "reviewer": review_model,
        },
    }


@router.get("/memory/{session_id}", dependencies=[Depends(require_client_key)])
async def titan_memory(session_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,80}", session_id):
        raise HTTPException(status_code=422, detail="Invalid session_id")
    messages = get_messages(session_id)
    return {"session_id": session_id, "messages": messages, "count": len(messages)}


@router.delete("/memory/{session_id}", dependencies=[Depends(require_client_key)])
async def titan_clear_memory(session_id: str) -> dict[str, Any]:
    if not __import__("re").fullmatch(r"[A-Za-z0-9_-]{8,80}", session_id):
        raise HTTPException(status_code=422, detail="Invalid session_id")
    deleted = clear_messages(session_id)
    return {"session_id": session_id, "deleted_messages": deleted}


@router.get("/tools", dependencies=[Depends(require_client_key)])
async def titan_tools() -> dict[str, Any]:
    return {
        "tools": [
            {
                "name": "calculate",
                "description": "Evaluate basic arithmetic safely; no code execution.",
                "endpoint": "POST /api/titan/tools/calculate",
                "input": {"expression": "2 * (3 + 4)"},
            },
            {
                "name": "text_stats",
                "description": "Count characters, words, sentences and lines.",
                "endpoint": "POST /api/titan/tools/text-stats",
                "input": {"text": "Example text."},
            },
        ]
    }


@router.post("/tools/calculate", dependencies=[Depends(require_client_key)])
async def titan_calculate(request: TitanToolRequest) -> dict[str, Any]:
    try:
        result = calculate(request.expression)
    except ToolInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"tool": "calculate", "expression": request.expression, "result": result}


@router.post("/tools/text-stats", dependencies=[Depends(require_client_key)])
async def titan_text_stats(request: TitanTextStatsRequest) -> dict[str, Any]:
    try:
        result = text_stats(request.text)
    except ToolInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"tool": "text_stats", "result": result}
