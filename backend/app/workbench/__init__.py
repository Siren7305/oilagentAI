"""Workbench: upload a dataset, train three classifiers, publish one of them.

Read the package in dependency order; each module owns one step of the run:

    datasets    parse the upload, map columns, report quality
    features    build the model matrix from the price series
    statistics  describe the raw and generated variables
    manifest    record what every feature is and where it came from
    estimators  build models, cut the sample in time order, tune
    metrics     score probabilities
    diagnostics per-model importance, coefficients and curves
    pricing     turn a probability into a price and an 80% interval
    horizon_evaluation  fit, score and diagnose one forecast horizon
    forecasts   refit on the full sample and project the next sessions
    training    run every horizon, then assemble the run result
    runs        persist, activate and read runs back
    agent_*     evidence for the assistant and the proposal lifecycle
    report/     export a completed run as JSON, CSV or a printable page
"""

from __future__ import annotations

from .agent_actions import (
    confirm_agent_action,
    create_agent_action,
    get_agent_action,
)
from .agent_context import build_agent_context, compact_agent_context_for_tool
from .datasets import get_dataset_summary, schema_contract, store_preview
from .errors import AgentActionConflictError, StaleAgentActionError
from .report import export_run
from .runs import (
    activate_workbench_run,
    create_run,
    get_backtest_evidence,
    get_latest_completed_run,
    get_run,
    list_runs,
)
from .training import train_dataset

__all__ = [
    "AgentActionConflictError",
    "StaleAgentActionError",
    "activate_workbench_run",
    "build_agent_context",
    "compact_agent_context_for_tool",
    "confirm_agent_action",
    "create_agent_action",
    "create_run",
    "export_run",
    "get_agent_action",
    "get_backtest_evidence",
    "get_dataset_summary",
    "get_latest_completed_run",
    "get_run",
    "list_runs",
    "schema_contract",
    "store_preview",
    "train_dataset",
]
