"""Run persistence, activation and retrieval."""

from __future__ import annotations

import pandas as pd

from copy import deepcopy
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import ActiveWorkbenchRun, WorkbenchDataset, WorkbenchRun, utcnow
from ..schemas import WorkbenchConfig

from .assessment import build_comparison_points, build_comparison_summary
from .constants import DEFAULT_DISPLAY_MODEL, MODEL_NAMES
from .datasets import _dataset_summary
from .estimators import confidence_at, direction_at
from .training import train_dataset

def create_run(
    session: Session,
    dataset_id: str,
    mapping: dict[str, str],
    config: WorkbenchConfig,
) -> dict:
    dataset = session.get(WorkbenchDataset, dataset_id)
    if dataset is None:
        raise LookupError("Không tìm thấy dataset")
    run = WorkbenchRun(
        dataset_id=dataset.id,
        status="running",
        target=config.target,
        mapping_json=mapping,
        config_json=config.model_dump(mode="json"),
    )
    session.add(run)
    session.commit()
    try:
        result = train_dataset(dataset, mapping, config)
        result["run_id"] = run.id
        result["filename"] = dataset.filename
        result["mapping"] = mapping
        result["config"] = config.model_dump(mode="json")
        result["generated_at"] = utcnow().isoformat()
        run.status = "completed"
        run.cutoff_date = pd.Timestamp(result["cutoff"]).date()
        # Column kept for storage compatibility; it now holds the model shown
        # by default, not the winner of a comparison.
        run.champion_model = result["display_model"]
        run.result_json = result
        run.completed_at = utcnow()
        session.commit()
        return _run_payload(run)
    except Exception as exc:
        run.status = "failed"
        run.error_text = str(exc)[:4000]
        run.completed_at = utcnow()
        session.commit()
        raise


def _refresh_comparison(payload: dict) -> None:
    """Rebuild the model comparison prose for runs saved before it was restructured.

    Older runs carry ``selection_reason`` - a single paragraph that ranked the
    models. Recomputing from the metrics they already store means reopening one
    shows the current, non-ranking wording without having to train again.
    """

    if payload.get("comparison_points"):
        return
    rows = (payload.get("train_test_split") or {}).get("metrics") or payload.get("model_summary") or []
    if not rows:
        return
    payload["comparison_points"] = build_comparison_points(rows)
    payload["comparison_summary"] = build_comparison_summary(rows)


# Ranking artefacts stored by runs saved before the champion was removed. They
# are dropped on read so an export never carries a stale "best model" claim.
LEGACY_RANKING_KEYS = (
    "champion_model",
    "automatic_champion_model",
    "champion_overridden",
    "selection_order",
    "selection_reason",
)


def _run_payload(run: WorkbenchRun) -> dict:
    if run.status == "completed":
        payload = {"status": run.status, **run.result_json}
        _refresh_comparison(payload)
        for key in LEGACY_RANKING_KEYS:
            payload.pop(key, None)
        payload.setdefault("model_ranking", None)
        # Keep the canonical mapping/config and a bounded dataset preview in
        # every hydrated run.  This lets the browser restore the four-step
        # workbench after refresh without re-uploading the source file.
        payload["mapping"] = dict(run.mapping_json or payload.get("mapping") or {})
        payload["config"] = dict(run.config_json or payload.get("config") or {})
        payload["dataset_summary"] = _dataset_summary(run.dataset)
        return payload
    return {
        "run_id": run.id,
        "dataset_id": run.dataset_id,
        "status": run.status,
        "target": run.target,
        "error": run.error_text,
        "created_at": run.created_at.isoformat(),
    }


def _display_model_of(payload: dict) -> str:
    """Which model a stored payload shows, tolerating pre-rename runs."""

    return (
        payload.get("display_model")
        or payload.get("selected_model")
        or payload.get("champion_model")
        or DEFAULT_DISPLAY_MODEL
    )


def _payload_for_selected_model(payload: dict, model_name: str) -> dict:
    """Hydrate the forecast fields of one model without mutating stored evidence.

    Switching models only changes which of the three already-computed results is
    repeated at the top level.  Nothing is refitted and nothing is ranked.
    """

    if model_name not in MODEL_NAMES:
        raise ValueError("Mô hình không nằm trong danh sách cho phép")
    result = deepcopy(payload)
    # Starting threshold from the run configuration; runs saved before the
    # per-model operating point was published fall back to it.
    default_threshold = float((result.get("config") or {}).get("probability_threshold", 0.5))
    for forecast in result.get("forecasts", []):
        prices = forecast.get("model_prices") or {}
        price = prices.get(model_name)
        if not isinstance(price, dict):
            raise ValueError(f"Run không có giá dự đoán cho {model_name}")
        probability = float(price["probability_up"])
        threshold = float(
            (forecast.get("model_thresholds") or {}).get(model_name, default_threshold)
        )
        forecast.update(
            {
                "model_name": model_name,
                "probability_up": probability,
                "threshold": threshold,
                "direction": direction_at(probability, threshold),
                "confidence": confidence_at(probability, threshold),
                "predicted_return": float(price["predicted_return"]),
                "predicted_price": float(price["predicted_price"]),
                "lower_80": float(price["lower_80"]),
                "upper_80": float(price["upper_80"]),
                "price_projection_method": price["method"],
            }
        )
    result["display_model"] = model_name
    result["selected_model"] = model_name
    result["model_ranking"] = None
    result.pop("champion_model", None)
    result.pop("automatic_champion_model", None)
    result.pop("champion_overridden", None)
    return result


def _active_record_for_run(session: Session, run: WorkbenchRun) -> ActiveWorkbenchRun | None:
    active = session.get(ActiveWorkbenchRun, run.target)
    return active if active is not None and active.run_id == run.id else None


def activate_workbench_run(
    session: Session,
    run_id: str,
    model_name: str | None = None,
    source_action_id: str | None = None,
) -> dict:
    run = session.get(WorkbenchRun, run_id)
    if run is None:
        raise LookupError("Không tìm thấy run")
    if run.status != "completed":
        raise ValueError("Chỉ có thể kích hoạt run đã hoàn tất")
    payload = _run_payload(run)
    selected_model = model_name or _display_model_of(payload)
    payload = _payload_for_selected_model(payload, selected_model)
    active = session.get(ActiveWorkbenchRun, run.target)
    now = utcnow()
    if active is None:
        active = ActiveWorkbenchRun(
            target=run.target,
            run_id=run.id,
            selected_model=selected_model,
            source_action_id=source_action_id,
            published_at=now,
            updated_at=now,
        )
        session.add(active)
    else:
        active.run_id = run.id
        active.selected_model = selected_model
        active.source_action_id = source_action_id
        active.published_at = now
        active.updated_at = now
    session.commit()
    payload["publication"] = {
        "status": "active",
        "target": run.target,
        "run_id": run.id,
        "selected_model": selected_model,
        "source_action_id": source_action_id,
        "published_at": active.published_at.isoformat(),
    }
    return payload


def get_run(session: Session, run_id: str) -> dict:
    run = session.get(WorkbenchRun, run_id)
    if run is None:
        raise LookupError("Không tìm thấy run")
    return _run_payload(run)


def _as_utc(value: datetime) -> datetime:
    """SQLite hands back naive datetimes; Postgres hands back aware ones."""

    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _finished_at(run: WorkbenchRun) -> datetime:
    return _as_utc(run.completed_at or run.created_at)


def get_latest_completed_run(session: Session, target: str) -> dict | None:
    """Return the run the app must reopen on for a benchmark.

    The newest completed run wins.  A training run that finished after the last
    publication is the forecast the user was actually working on, so reopening
    the app must not drag the older published run back over it — that made the
    workbench, Overview and the exports show stale forecasts until the user
    noticed and retrained.

    Publishing stays authoritative in the other direction: activating a run is
    a deliberate act, so a publication made *after* the newest run finished
    still wins, including when it points at an older run.
    """

    run = session.scalar(
        select(WorkbenchRun)
        .where(WorkbenchRun.status == "completed", WorkbenchRun.target == target)
        .order_by(WorkbenchRun.completed_at.desc(), WorkbenchRun.created_at.desc())
        .limit(1)
    )
    active = session.get(ActiveWorkbenchRun, target)
    active_run = session.get(WorkbenchRun, active.run_id) if active is not None else None
    if active_run is not None and (active_run.status != "completed" or active_run.target != target):
        active_run = None
    superseded = (
        active is not None
        and active_run is not None
        and run is not None
        and active_run.id != run.id
        and _as_utc(active.published_at) < _finished_at(run)
    )
    if active is not None and active_run is not None and not superseded:
        payload = _payload_for_selected_model(_run_payload(active_run), active.selected_model)
        payload["publication"] = {
            "status": "active",
            "target": target,
            "run_id": active_run.id,
            "selected_model": active.selected_model,
            "source_action_id": active.source_action_id,
            "published_at": active.published_at.isoformat(),
        }
        return payload
    return _run_payload(run) if run is not None else None


def get_backtest_evidence(
    session: Session,
    workbench_run_id: str,
    offset: int = 0,
    limit: int = 50,
) -> dict:
    run = session.get(WorkbenchRun, workbench_run_id)
    if run is None:
        raise LookupError("Không tìm thấy run")
    if run.status != "completed":
        raise ValueError("Run chưa hoàn tất")
    split = (run.result_json or {}).get("train_test_split") or {}
    rows = split.get("comparison_rows") or []
    total = len(rows)
    items = rows[offset : offset + limit]
    return {
        "workbench_run_id": run.id,
        "target": run.target,
        "horizon": split.get("comparison_horizon"),
        "offset": offset,
        "limit": limit,
        "total": total,
        "has_more": offset + len(items) < total,
        "items": items,
    }


def list_runs(session: Session, limit: int = 50) -> dict:
    runs = session.scalars(
        select(WorkbenchRun).order_by(WorkbenchRun.created_at.desc()).limit(limit)
    ).all()
    items = []
    for run in runs:
        result = run.result_json or {}
        items.append(
            {
                "run_id": run.id,
                "dataset_id": run.dataset_id,
                "status": run.status,
                "target": run.target,
                "cutoff": run.cutoff_date.isoformat() if run.cutoff_date else None,
                "display_model": run.champion_model,
                "forecast_count": len(result.get("forecasts", [])),
                "created_at": run.created_at.isoformat(),
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
                "error": run.error_text,
            }
        )
    return {"runs": items, "count": len(items)}
