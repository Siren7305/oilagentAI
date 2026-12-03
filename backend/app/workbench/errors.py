"""Errors raised by the agent-action lifecycle."""

from __future__ import annotations

class AgentActionConflictError(ValueError):
    """The idempotency key or action state conflicts with the request."""


class StaleAgentActionError(ValueError):
    """The proposal no longer points at the authoritative published run."""
