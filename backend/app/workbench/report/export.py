"""Export a completed run as JSON, CSV or the standalone HTML report."""

from __future__ import annotations

import json
from io import StringIO

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models import AgentAction, WorkbenchRun
from ..runs import _active_record_for_run, _payload_for_selected_model
from .document import render_report_html

AGENT_ACTION_SCAN_LIMIT = 30
DROPPED_FORECAST_KEYS = {"model_probabilities", "model_prices"}
PRICE_FIELDS = ("predicted_return", "predicted_price", "lower_80", "upper_80")


def _agent_actions_for_run(session: Session, run: WorkbenchRun) -> list[AgentAction]:
    """Proposals that produced or targeted this run, newest first."""

    actions = session.scalars(
        select(AgentAction)
        .where(AgentAction.target == run.target)
        .order_by(AgentAction.created_at.desc())
        .limit(AGENT_ACTION_SCAN_LIMIT)
    ).all()
    return [
        item
        for item in actions
        if item.source_run_id == run.id or (item.result_json or {}).get("run_id") == run.id
    ]


def _forecast_csv(result: dict) -> bytes:
    rows = []
    for forecast in result["forecasts"]:
        row = {key: value for key, value in forecast.items() if key not in DROPPED_FORECAST_KEYS}
        row.update({f"probability_{name}": value for name, value in forecast["model_probabilities"].items()})
        for model_name, price in (forecast.get("model_prices") or {}).items():
            for field in PRICE_FIELDS:
                row[f"{field}_{model_name}"] = price.get(field)
        rows.append(row)
    output = StringIO()
    pd.DataFrame(rows).to_csv(output, index=False)
    return output.getvalue().encode("utf-8-sig")


def _published_payload(session: Session, run: WorkbenchRun, result: dict) -> dict:
    """The report follows the published model when the run is the active one."""

    active = _active_record_for_run(session, run)
    if active is None:
        return result
    payload = _payload_for_selected_model(result, active.selected_model)
    payload["publication"] = {
        "status": "active",
        "target": run.target,
        "run_id": run.id,
        "selected_model": active.selected_model,
        "source_action_id": active.source_action_id,
        "published_at": active.published_at.isoformat(),
    }
    return payload


def export_run(session: Session, run_id: str, export_format: str) -> tuple[bytes, str, str]:
    run = session.get(WorkbenchRun, run_id)
    if run is None:
        raise LookupError("Không tìm thấy run")
    if run.status != "completed":
        raise ValueError("Chỉ có thể xuất run đã hoàn tất")
    result = {"status": run.status, **run.result_json}

    if export_format == "json":
        return (
            json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8"),
            "application/json; charset=utf-8",
            f"oil-workbench-{run.id}.json",
        )
    if export_format == "csv":
        return _forecast_csv(result), "text/csv; charset=utf-8", f"oil-workbench-{run.id}.csv"
    if export_format == "html":
        payload = _published_payload(session, run, result)
        html = render_report_html(run, payload, _agent_actions_for_run(session, run))
        return html.encode("utf-8"), "text/html; charset=utf-8", f"oil-workbench-{run.id}.html"
    raise ValueError("format phải là json, csv hoặc html")
