"""Assistant plumbing: context in, sanitised answer out."""

from __future__ import annotations

from .constants import AGENT_CONTRACT_VERSION, DISCLAIMER
from .context import build_chat_context, direct_system_prompt
from .direct_answer import answer_with_direct_provider
from .fallback import local_chat_answer
from .n8n_answer import answer_with_n8n
from .responses import chat_response, sanitize_agent_error, sanitize_report_sections, sanitize_chat_action
from .strategies import STRATEGY_PROFILES, detect_horizon, detect_strategy, render_playbook, strategy_answer, strategy_menu

__all__ = [
    "AGENT_CONTRACT_VERSION",
    "DISCLAIMER",
    "STRATEGY_PROFILES",
    "answer_with_direct_provider",
    "answer_with_n8n",
    "build_chat_context",
    "chat_response",
    "detect_horizon",
    "detect_strategy",
    "direct_system_prompt",
    "local_chat_answer",
    "render_playbook",
    "sanitize_agent_error",
    "sanitize_chat_action",
    "sanitize_report_sections",
    "strategy_answer",
    "strategy_menu",
]
