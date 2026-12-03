"""The n8n path: Gemini, OpenAI and Groq answer through their workflow.

The reply is trusted only when it carries the contract version plus proof of
which workflow produced it. Anything else falls back to the deterministic
answer, so a reply can never be labelled as a model that did not write it.
"""

from __future__ import annotations

import re

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..config import Settings
from ..integrations import provider_runtime, record_ai_error, record_ai_verified
from ..n8n import proxy_to_n8n
from ..schemas import ChatRequest
from .constants import AGENT_CONTRACT_VERSION, DISCLAIMER
from .fallback import local_chat_answer
from .responses import sanitize_agent_error, sanitize_chat_action, sanitize_report_sections

FALLBACK_ROUTE = "local_fallback"
FALLBACK_PROVIDER = "local_deterministic"
MAX_ANSWER_CHARS = 12000
MAX_CITATIONS = 10
ID_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,80}")
TRACE_ID_PATTERN = re.compile(r"[A-Za-z0-9_.:-]{1,80}")
NO_ANSWER = "Không nhận được câu trả lời từ trợ lý."


def _runtime_of(result: dict) -> dict:
    runtime = result.get("runtime")
    return runtime if isinstance(runtime, dict) else {}


def _is_verified(result: dict, provider: str, expected_route: str) -> bool:
    """Contract, provider, route and execution id together are the proof."""

    runtime = _runtime_of(result)
    return (
        result.get("contract_version") == AGENT_CONTRACT_VERSION
        and runtime.get("provider") == provider
        and runtime.get("route") == expected_route
        and bool(str(runtime.get("execution_id") or "").strip())
    )


def _matched(pattern: re.Pattern[str], value) -> str | None:
    text = str(value or "")
    return text if pattern.fullmatch(text) else None


def _citations(value) -> list[dict]:
    if not isinstance(value, list):
        return []
    return [
        {"title": str(item.get("title") or item["url"]), "url": str(item["url"])}
        for item in value[:MAX_CITATIONS]
        if isinstance(item, dict) and str(item.get("url", "")).startswith("https://")
    ]


def _source_note(citations: list[dict], fallback: bool) -> str:
    return (
        "U.S. Energy Information Administration (EIA) và dữ liệu mô hình"
        + ("; GDELT theo các URL được trích dẫn" if citations else "")
        + ("; câu trả lời dự phòng tại API" if fallback else "")
    )


async def _call_workflow(
    settings: Settings, body: ChatRequest, context: dict, payload: dict, runtime: dict
) -> tuple[dict, str | None]:
    """The workflow reply, or the deterministic answer and why it was used."""

    try:
        result = await proxy_to_n8n(
            runtime["webhook_url"], payload, settings.chat_timeout_seconds, settings.n8n_webhook_token
        )
    except HTTPException:
        return (
            {"answer": local_chat_answer(body.question, context), "citations": []},
            f"n8n/{body.provider} chưa được cấu hình hoặc không phản hồi.",
        )
    if not isinstance(result, dict):
        result = {}
    if not _is_verified(result, body.provider, runtime["route"]):
        # Fail closed when the configured webhook still points at a legacy,
        # wrong-provider or unverified workflow.
        return (
            {"answer": local_chat_answer(body.question, context), "citations": []},
            "n8n trả về hợp đồng hoặc bằng chứng execution AI không hợp lệ.",
        )
    return result, None


def _payload(
    result: dict,
    body: ChatRequest,
    context: dict,
    runtime: dict,
    fallback: bool,
    session: Session,
) -> dict:
    result_runtime = _runtime_of(result)
    citations = _citations(result.get("citations"))
    workbench_context = context.get("workbench") or {}
    return {
        "answer": str(result.get("answer") or NO_ANSWER)[:MAX_ANSWER_CHARS],
        "citations": citations,
        "report_sections": sanitize_report_sections(result.get("report_sections")),
        "action": sanitize_chat_action(result.get("action"), session, context),
        "error": sanitize_agent_error(result.get("error")),
        "trace_id": _matched(TRACE_ID_PATTERN, result.get("trace_id")),
        "runtime": {
            "route": FALLBACK_ROUTE if fallback else runtime["route"],
            "provider": FALLBACK_PROVIDER if fallback else body.provider,
            "verified": not fallback,
            "contract_version": None if fallback else AGENT_CONTRACT_VERSION,
            "model": None if fallback else runtime["model"],
            "execution_id": None if fallback else _matched(ID_PATTERN, result_runtime.get("execution_id")),
            "workflow_id": None if fallback else _matched(ID_PATTERN, result_runtime.get("workflow_id")),
        },
        "as_of": workbench_context.get("cutoff_date") or context.get("as_of"),
        "benchmark": body.benchmark,
        "source": _source_note(citations, fallback),
        "disclaimer": DISCLAIMER,
    }


async def answer_with_n8n(
    session: Session, settings: Settings, body: ChatRequest, context: dict, payload: dict
) -> dict:
    runtime = provider_runtime(settings, body.provider)
    result, fallback_reason = await _call_workflow(settings, body, context, payload, runtime)
    if fallback_reason:
        record_ai_error(session, settings, body.provider, fallback_reason)
    else:
        record_ai_verified(session, settings, body.provider)
    return _payload(result, body, context, runtime, fallback_reason is not None, session)
