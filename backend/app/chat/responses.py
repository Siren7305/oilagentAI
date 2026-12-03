"""Shaping and sanitising what leaves the chat endpoint."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from ..workbench import get_agent_action
from .constants import AGENT_CONTRACT_VERSION, DISCLAIMER


def chat_response(
    answer: str,
    context: dict,
    *,
    fallback: bool,
    route: str,
    provider: str,
    model: str | None,
    error: str | None = None,
) -> dict:
    """Chat payload for the direct provider path."""

    return {
        "answer": answer,
        "citations": [],
        "report_sections": [],
        "action": None,
        "error": error,
        "trace_id": None,
        "runtime": {
            "route": route,
            "provider": "local_deterministic" if fallback else provider,
            "verified": not fallback,
            "contract_version": None if fallback else AGENT_CONTRACT_VERSION,
            "model": model,
            "execution_id": None,
            "workflow_id": None,
        },
        "as_of": context.get("as_of"),
        "benchmark": context.get("benchmark"),
        "source": (
            "U.S. Energy Information Administration (EIA) và dữ liệu mô hình"
            + ("; câu trả lời dự phòng tại API" if fallback else "; gọi thẳng API nhà cung cấp")
        ),
        "disclaimer": DISCLAIMER,
    }


def sanitize_report_sections(value) -> list[dict]:
    if not isinstance(value, list):
        return []
    sections: list[dict] = []
    for item in value[:8]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()[:120]
        content = str(item.get("content") or "").strip()[:4000]
        if title and content:
            sections.append({"title": title, "content": content})
    return sections


def sanitize_agent_error(value) -> dict | None:
    if value is None:
        return None
    if isinstance(value, dict):
        code = str(value.get("code") or "agent_error")[:80]
        message = str(value.get("message") or "AI Agent không thể hoàn tất yêu cầu.")[:500]
    else:
        code = "agent_error"
        message = str(value)[:500]
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,80}", code):
        code = "agent_error"
    return {"code": code, "message": message}


def sanitize_chat_action(value, session: Session, context: dict) -> dict | None:
    """Return only an action that the backend has persisted and verified."""

    if not isinstance(value, dict):
        return None
    action_id = str(value.get("action_id") or "")
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", action_id):
        return None
    try:
        authoritative = get_agent_action(session, action_id)
    except LookupError:
        return None
    expected_run_id = ((context.get("workbench") or {}).get("run_id"))
    if expected_run_id and authoritative.get("source_run_id") != expected_run_id:
        return None
    return {
        "action_id": authoritative["action_id"],
        "status": authoritative["status"],
        "source_run_id": authoritative["source_run_id"],
        "target": authoritative["target"],
        "model_name": authoritative["model_name"],
        "reason": authoritative["reason"],
        "confirmation_required": authoritative["confirmation_required"],
        "confirm_endpoint": f"/api/v1/agent/actions/{authoritative['action_id']}/confirm",
    }
