"""Table fragments of the run summary: metrics, lineage, forecasts, agent log.

These are the short tables of sections 3, 4, 9 and 10 — one row builder each,
so the page template in :mod:`document` stays readable as a document outline.
"""

from __future__ import annotations

from html import escape

from ...models import AgentAction


def metric_rows(model_metrics: list[dict]) -> str:
    rows = ""
    for item in model_metrics:
        auc = "—" if item.get("roc_auc") is None else f"{float(item['roc_auc']):.3f}"
        rows += (
            "<tr>"
            f"<td>{escape(str(item.get('model_name')))}</td>"
            f"<td>{float(item.get('directional_accuracy', 0)):.1%}</td>"
            f"<td>{float(item.get('f1_score', 0)):.1%}</td>"
            f"<td>{auc}</td>"
            f"<td>{int(item.get('observations', 0))}</td>"
            "</tr>"
        )
    return rows


def forecast_rows(forecasts: list[dict]) -> str:
    def row(item: dict) -> str:
        # Runs saved before the tuned operating point was published carry no
        # threshold; the dash keeps those reports readable instead of failing.
        threshold = item.get("threshold")
        threshold_cell = "—" if threshold is None else f"{float(threshold):.2f}"
        return (
            "<tr>"
            f"<td>T+{int(item['horizon'])}</td>"
            f"<td>{escape(str(item['target_date']))}</td>"
            f"<td>{float(item['predicted_price']):.2f}</td>"
            f"<td>{float(item['lower_80']):.2f} – {float(item['upper_80']):.2f}</td>"
            f"<td>{float(item['probability_up']):.1%}</td>"
            f"<td>{threshold_cell}</td>"
            f"<td>{'Tăng' if item.get('direction') == 'up' else 'Không tăng'}</td>"
            "</tr>"
        )

    return "".join(row(item) for item in forecasts)


def source_mapping_rows(manifest: dict) -> str:
    return "".join(
        "<tr>"
        f"<td>{escape(str(item.get('canonical_field')))}</td>"
        f"<td>{escape(str(item.get('source_column') or 'Tính từ biến nguồn'))}</td>"
        f"<td>{escape(str(item.get('role')))}</td>"
        f"<td>{escape(str(item.get('description')))}</td>"
        "</tr>"
        for item in manifest.get("source_mapping", [])
    )


def feature_definition_rows(manifest: dict) -> str:
    return "".join(
        "<tr>"
        f"<td>{escape(str(item.get('name')))}</td>"
        f"<td>{escape(str(item.get('group')))}</td>"
        f"<td>{escape(', '.join(item.get('source_fields') or []))}</td>"
        f"<td>{escape(str(item.get('description')))}</td>"
        "</tr>"
        for item in manifest.get("feature_definitions", [])
    )


def agent_action_rows(actions: list[AgentAction]) -> str:
    if not actions:
        return '<tr><td colspan="6">Không có hành động AI Agent liên quan đến run này.</td></tr>'
    return "".join(
        "<tr>"
        f"<td>{escape(item.id)}</td><td>{escape(item.source)}</td>"
        f"<td>{escape(item.requested_model)}</td><td>{escape(item.status)}</td>"
        f"<td>{escape(item.reason)}</td><td>{escape(item.created_at.isoformat())}</td>"
        "</tr>"
        for item in actions
    )


def warning_items(warnings: list) -> str:
    return "".join(f"<li>{escape(str(item))}</li>" for item in warnings) or "<li>Không có cảnh báo.</li>"
