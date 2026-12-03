"""Bearer-token routes consumed by n8n and the assistant tools."""

from __future__ import annotations

from datetime import date
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..config import Settings
from ..dependencies import get_app_settings, get_service, get_session
from ..eia import EIAError
from ..news import GDELTError
from ..schemas import (
    AgentActionProposal,
    ForecastRequest,
    IngestRequest,
    NewsRequest,
    SettleRequest,
)
from ..security import require_internal
from ..services import OilService
from ..workbench import (
    AgentActionConflictError,
    StaleAgentActionError,
    build_agent_context,
    compact_agent_context_for_tool,
    create_agent_action,
    get_agent_action,
    get_backtest_evidence,
)

router = APIRouter()


@router.get("/internal/v1/agent/context", dependencies=[Depends(require_internal)])
def internal_agent_context(
    workbench_run_id: str | None = Query(default=None, max_length=36),
    target: str = Query(default="brent", pattern="^(brent|wti)$"),
    context_request: str = Query(default="full", pattern="^(full|dashboard)$"),
    session: Session = Depends(get_session),
):
    workbench_run_id = workbench_run_id or None
    if workbench_run_id and not re.fullmatch(r"[0-9a-fA-F-]{36}", workbench_run_id):
        raise HTTPException(status_code=422, detail="workbench_run_id không hợp lệ")
    try:
        context = build_agent_context(session, workbench_run_id, target)
        return compact_agent_context_for_tool(context) if context_request == "dashboard" else context
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/internal/v1/agent/backtest", dependencies=[Depends(require_internal)])
def internal_agent_backtest(
    workbench_run_id: str = Query(min_length=36, max_length=36),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    session: Session = Depends(get_session),
):
    try:
        return get_backtest_evidence(session, workbench_run_id, offset, limit)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/internal/v1/agent/actions", dependencies=[Depends(require_internal)])
def internal_agent_action_proposal(
    body: AgentActionProposal,
    session: Session = Depends(get_session),
):
    try:
        return create_agent_action(
            session,
            body.source_run_id,
            body.model_name,
            body.reason,
            body.idempotency_key,
            body.source,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (AgentActionConflictError, StaleAgentActionError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/internal/v1/agent/actions/{action_id}", dependencies=[Depends(require_internal)])
def internal_agent_action_status(
    action_id: str,
    session: Session = Depends(get_session),
):
    try:
        return get_agent_action(session, action_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/internal/v1/ingest", dependencies=[Depends(require_internal)])
def internal_ingest(body: IngestRequest, service: OilService = Depends(get_service), settings: Settings = Depends(get_app_settings)):
    try:
        if body.rows is not None:
            rows = []
            for benchmark, values in body.rows.items():
                rows.extend(
                    {
                        "benchmark": benchmark,
                        "trade_date": item.trade_date,
                        "close": item.close,
                        "source": item.source,
                    }
                    for item in values
                )
            return service.ingest_rows(rows)
        start = body.start or date.fromisoformat(settings.eia_start_date)
        return service.ingest_from_eia(body.benchmarks, start, body.end)
    except (EIAError, ValueError) as exc:
        raise HTTPException(status_code=502 if isinstance(exc, EIAError) else 422, detail=str(exc)) from exc


@router.post("/internal/v1/forecast", dependencies=[Depends(require_internal)])
def internal_forecast(body: ForecastRequest, service: OilService = Depends(get_service)):
    try:
        return service.forecast(
            body.mode,
            body.as_of_date,
            body.target_date,
            body.batch_id,
            body.horizon,
            body.benchmark,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/internal/v1/settle", dependencies=[Depends(require_internal)])
def internal_settle(body: SettleRequest, service: OilService = Depends(get_service)):
    return service.settle(body.target_date, body.benchmark, body.batch_id)


@router.post("/internal/v1/news", dependencies=[Depends(require_internal)])
def internal_news(body: NewsRequest, service: OilService = Depends(get_service)):
    try:
        return service.ingest_news(body.query, body.max_records)
    except GDELTError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/internal/v1/tools/latest-forecast", dependencies=[Depends(require_internal)])
def tool_latest(
    mode: str = Query(default="live", pattern="^(replay|live)$"),
    benchmark: str = Query(default="brent", pattern="^(brent|wti)$"),
    service: OilService = Depends(get_service),
):
    return service.latest_forecast_tool(mode, benchmark)


@router.get("/internal/v1/tools/model-metrics", dependencies=[Depends(require_internal)])
def tool_metrics(
    mode: str = Query(default="live", pattern="^(replay|live)$"),
    benchmark: str = Query(default="brent", pattern="^(brent|wti)$"),
    service: OilService = Depends(get_service),
):
    return service.metrics_tool(mode, benchmark)


@router.get("/internal/v1/tools/series-window", dependencies=[Depends(require_internal)])
def tool_series(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    mode: str = Query(default="live", pattern="^(replay|live)$"),
    benchmark: str = Query(default="brent", pattern="^(brent|wti)$"),
    service: OilService = Depends(get_service),
):
    return service.series_tool(from_date, to_date, mode, benchmark)


@router.get("/internal/v1/tools/feature-summary", dependencies=[Depends(require_internal)])
def tool_features(
    benchmark: str = Query(default="brent", pattern="^(brent|wti)$"),
    as_of: date | None = Query(default=None),
    service: OilService = Depends(get_service),
):
    try:
        return service.feature_summary_tool(benchmark, as_of)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/internal/v1/tools/news-context", dependencies=[Depends(require_internal)])
def tool_news(
    limit: int = Query(default=10, ge=1, le=10),
    service: OilService = Depends(get_service),
):
    return service.news_context_tool(limit)
