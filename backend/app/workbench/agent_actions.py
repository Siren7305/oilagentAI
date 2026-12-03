"""Proposal lifecycle: create, inspect, confirm."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ..models import AgentAction, WorkbenchDataset, WorkbenchRun, utcnow
from ..schemas import WorkbenchConfig

from .constants import MODEL_NAMES
from .errors import AgentActionConflictError, StaleAgentActionError
from .runs import activate_workbench_run, create_run, get_latest_completed_run

def _action_payload(action: AgentAction) -> dict:
    return {
        "action_id": action.id,
        "action_type": action.action_type,
        "status": action.status,
        "source": action.source,
        "source_run_id": action.source_run_id,
        "target": action.target,
        "dataset_hash": action.dataset_hash,
        "model_name": action.requested_model,
        "reason": action.reason,
        "context": action.context_json,
        "result": action.result_json,
        "error": action.error_text,
        "confirmation_required": action.status == "proposed",
        "created_at": action.created_at.isoformat(),
        "updated_at": action.updated_at.isoformat(),
        "confirmed_at": action.confirmed_at.isoformat() if action.confirmed_at else None,
        "completed_at": action.completed_at.isoformat() if action.completed_at else None,
    }


def get_agent_action(session: Session, action_id: str) -> dict:
    action = session.get(AgentAction, action_id)
    if action is None:
        raise LookupError("Không tìm thấy đề xuất của AI Agent")
    return _action_payload(action)


@dataclass(frozen=True)
class Proposal:
    """What the caller asked for, before anything is checked against the run."""

    source_run_id: str
    model_name: str
    reason: str
    source: str


def _repeats(existing: AgentAction, proposal: Proposal) -> bool:
    """Same key, same content: a retry rather than a different request."""

    return (
        existing.source_run_id == proposal.source_run_id
        and existing.requested_model == proposal.model_name
        and existing.reason == proposal.reason
        and existing.source == proposal.source
    )


def _replayed_payload(existing: AgentAction, proposal: Proposal) -> dict:
    if not _repeats(existing, proposal):
        raise AgentActionConflictError("Idempotency key đã được dùng cho nội dung khác")
    return _action_payload(existing)


def _publishable_run(session: Session, proposal: Proposal) -> tuple[WorkbenchRun, WorkbenchDataset, dict]:
    """The source run, only if it is still the current one and still intact."""

    run = session.get(WorkbenchRun, proposal.source_run_id)
    if run is None:
        raise LookupError("Không tìm thấy run nguồn")
    if run.status != "completed":
        raise ValueError("Run nguồn chưa hoàn tất")
    authoritative = get_latest_completed_run(session, run.target)
    if authoritative is None or authoritative.get("run_id") != run.id:
        raise StaleAgentActionError("Run nguồn không còn là run đang được công bố/hiện hành")
    result = run.result_json or {}
    dataset = session.get(WorkbenchDataset, run.dataset_id)
    if dataset is None or result.get("dataset_hash") != dataset.content_hash:
        raise ValueError("Dataset hash của run không còn hợp lệ")
    return run, dataset, result


def _require_model_evidence(result: dict, model_name: str) -> None:
    """A model may only be proposed when the run actually scored and priced it."""

    if model_name not in MODEL_NAMES:
        raise ValueError("Mô hình không nằm trong danh sách cho phép")
    if not any(item.get("model_name") == model_name for item in result.get("model_summary", [])):
        raise ValueError("Run không có metric cho mô hình được đề xuất")
    if not all(model_name in (item.get("model_prices") or {}) for item in result.get("forecasts", [])):
        raise ValueError("Run không có giá dự đoán cho mô hình được đề xuất")


def _proposal_context(run: WorkbenchRun, dataset: WorkbenchDataset, result: dict, model_name: str) -> dict:
    """The evidence snapshot stored with the proposal, so it can be audited later."""

    manifest = result.get("feature_manifest") or {}
    return {
        "dataset_hash": dataset.content_hash,
        "cutoff": result.get("cutoff"),
        "model_metrics": next(
            item for item in result.get("model_summary", []) if item.get("model_name") == model_name
        ),
        "holdout_metrics": next(
            (
                item
                for item in (result.get("train_test_split") or {}).get("metrics", [])
                if item.get("model_name") == model_name
            ),
            None,
        ),
        "forecast_horizons": [item.get("horizon") for item in result.get("forecasts", [])],
        "feature_manifest_version": manifest.get("version"),
        "generated_feature_count": manifest.get("generated_feature_count"),
        "source_completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }


def _existing_action(session: Session, idempotency_key: str) -> AgentAction | None:
    return session.scalar(select(AgentAction).where(AgentAction.idempotency_key == idempotency_key))


def create_agent_action(
    session: Session,
    source_run_id: str,
    model_name: str,
    reason: str,
    idempotency_key: str,
    source: str = "n8n_gemini",
) -> dict:
    proposal = Proposal(source_run_id, model_name, reason.strip(), source)
    existing = _existing_action(session, idempotency_key)
    if existing is not None:
        return _replayed_payload(existing, proposal)

    run, dataset, result = _publishable_run(session, proposal)
    _require_model_evidence(result, model_name)
    action = AgentAction(
        idempotency_key=idempotency_key,
        source=source,
        action_type="select_and_run",
        source_run_id=run.id,
        target=run.target,
        dataset_hash=dataset.content_hash,
        requested_model=model_name,
        reason=proposal.reason,
        context_json=_proposal_context(run, dataset, result, model_name),
        status="proposed",
    )
    session.add(action)
    try:
        session.commit()
    except IntegrityError:
        # Another request inserted the same key between the read above and
        # this commit; treat it exactly like the replay path.
        session.rollback()
        concurrent = _existing_action(session, idempotency_key)
        if concurrent is None:
            raise
        return _replayed_payload(concurrent, proposal)
    return _action_payload(action)


def confirm_agent_action(session: Session, action_id: str) -> dict:
    action = session.get(AgentAction, action_id)
    if action is None:
        raise LookupError("Không tìm thấy đề xuất của AI Agent")
    if action.status == "completed":
        return _action_payload(action)
    if action.status != "proposed":
        raise AgentActionConflictError(f"Không thể xác nhận action ở trạng thái {action.status}")
    authoritative = get_latest_completed_run(session, action.target)
    if authoritative is None or authoritative.get("run_id") != action.source_run_id:
        raise StaleAgentActionError("Đề xuất đã cũ vì run hiện hành đã thay đổi")
    source_run = session.get(WorkbenchRun, action.source_run_id)
    if source_run is None or source_run.status != "completed":
        raise StaleAgentActionError("Run nguồn không còn khả dụng")
    action.status = "running"
    action.confirmed_at = utcnow()
    action.updated_at = utcnow()
    session.commit()
    try:
        config_data = deepcopy(source_run.config_json or {})
        config_data["model_override"] = action.requested_model
        config = WorkbenchConfig.model_validate(config_data)
        new_run = create_run(
            session,
            source_run.dataset_id,
            deepcopy(source_run.mapping_json or {}),
            config,
        )
        activated = activate_workbench_run(
            session,
            new_run["run_id"],
            action.requested_model,
            source_action_id=action.id,
        )
        action.status = "completed"
        action.result_json = {
            "run_id": new_run["run_id"],
            "target": action.target,
            "selected_model": action.requested_model,
            "dataset_hash": new_run.get("dataset_hash"),
            "publication": activated.get("publication"),
        }
        action.completed_at = utcnow()
        action.updated_at = utcnow()
        session.commit()
        return _action_payload(action)
    except Exception as exc:
        action.status = "failed"
        action.error_text = str(exc)[:4000]
        action.completed_at = utcnow()
        action.updated_at = utcnow()
        session.commit()
        raise
