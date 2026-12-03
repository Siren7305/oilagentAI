"""Dataset upload, training, run activation and export."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..config import Settings
from ..dependencies import get_app_settings, get_session
from ..schemas import AgentActionConfirm, WorkbenchActivateRequest, WorkbenchTrainRequest
from ..security import require_public
from ..workbench import (
    AgentActionConflictError,
    StaleAgentActionError,
    activate_workbench_run,
    confirm_agent_action,
    create_run,
    export_run,
    get_dataset_summary,
    get_latest_completed_run,
    get_run,
    list_runs,
    schema_contract,
    store_preview,
)

router = APIRouter()


@router.get("/api/v1/workbench/schema", dependencies=[Depends(require_public)])
def workbench_schema(settings: Settings = Depends(get_app_settings)):
    return schema_contract(settings.workbench_max_upload_bytes, settings.workbench_max_rows)


@router.post("/api/v1/workbench/preview", dependencies=[Depends(require_public)])
async def workbench_preview(
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
):
    filename = Path(file.filename or "").name
    if not filename:
        raise HTTPException(status_code=422, detail="Tên tệp không hợp lệ")
    # Read one byte past the cap so oversized bodies are rejected without retaining them.
    content = await file.read(settings.workbench_max_upload_bytes + 1)
    await file.close()
    if len(content) > settings.workbench_max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Tệp vượt quá giới hạn {settings.workbench_max_upload_bytes} byte",
        )
    try:
        return store_preview(session, content, filename, settings.workbench_max_rows)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/v1/workbench/train", dependencies=[Depends(require_public)])
def workbench_train(
    body: WorkbenchTrainRequest,
    session: Session = Depends(get_session),
):
    try:
        return create_run(session, body.dataset_id, body.mapping, body.config)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ImportError, ModuleNotFoundError) as exc:
        raise HTTPException(status_code=503, detail=f"Thiếu dependency mô hình: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/v1/workbench/runs", dependencies=[Depends(require_public)])
def workbench_runs(
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session),
):
    return list_runs(session, limit)


@router.get("/api/v1/workbench/datasets/{dataset_id}", dependencies=[Depends(require_public)])
def workbench_dataset(dataset_id: str, session: Session = Depends(get_session)):
    try:
        return get_dataset_summary(session, dataset_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/v1/workbench/active", dependencies=[Depends(require_public)])
def workbench_active(
    target: str = Query(default="brent", pattern="^(brent|wti)$"),
    session: Session = Depends(get_session),
):
    run = get_latest_completed_run(session, target)
    return run if run is not None else {"status": "empty", "target": target}


@router.get("/api/v1/workbench/runs/{run_id}", dependencies=[Depends(require_public)])
def workbench_run(run_id: str, session: Session = Depends(get_session)):
    try:
        return get_run(session, run_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/workbench/runs/{run_id}/activate", dependencies=[Depends(require_public)])
def workbench_activate(
    run_id: str,
    body: WorkbenchActivateRequest,
    session: Session = Depends(get_session),
):
    try:
        return activate_workbench_run(session, run_id, body.model_name)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/api/v1/agent/actions/{action_id}/confirm", dependencies=[Depends(require_public)])
def agent_action_confirm(
    action_id: str,
    body: AgentActionConfirm,
    session: Session = Depends(get_session),
):
    del body  # The typed body is an explicit confirmation gate; it carries no overrides.
    try:
        return confirm_agent_action(session, action_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (AgentActionConflictError, StaleAgentActionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (ImportError, ModuleNotFoundError) as exc:
        raise HTTPException(status_code=503, detail=f"Thiếu dependency mô hình: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/api/v1/workbench/runs/{run_id}/export", dependencies=[Depends(require_public)])
def workbench_export(
    run_id: str,
    format: str = Query(pattern="^(json|csv|html)$"),
    session: Session = Depends(get_session),
):
    try:
        content, media_type, filename = export_run(session, run_id, format)
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
