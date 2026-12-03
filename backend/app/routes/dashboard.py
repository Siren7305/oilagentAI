"""Public dashboard, market refresh and replay routes."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import Settings
from ..dependencies import get_app_settings, get_service, get_session
from ..eia import EIAError
from ..n8n import proxy_to_n8n
from ..schemas import LiveRefreshRequest, ReplayRequest
from ..security import require_public
from ..services import OilService

router = APIRouter()


@router.get("/health")
def health(session: Session = Depends(get_session)):
    try:
        session.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - driver/network specific
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    return {"status": "ok", "database": "ok"}


@router.get("/api/v1/dashboard", dependencies=[Depends(require_public)])
def dashboard(
    mode: str = Query(pattern="^(replay|live)$"),
    benchmark: str = Query(default="brent", pattern="^(brent|wti)$"),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    service: OilService = Depends(get_service),
):
    if from_date and to_date and from_date > to_date:
        raise HTTPException(status_code=422, detail="from must not be after to")
    return service.dashboard(mode, benchmark, from_date, to_date)


@router.get("/api/v1/runs/{batch_id}", dependencies=[Depends(require_public)])
def run_detail(batch_id: str, service: OilService = Depends(get_service)):
    try:
        return service.batch_detail(batch_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/market/refresh", dependencies=[Depends(require_public)])
def market_refresh(body: LiveRefreshRequest, service: OilService = Depends(get_service)):
    try:
        return service.refresh_market(body.benchmarks, body.lookback_days, body.run_forecast)
    except EIAError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/api/v1/replay", dependencies=[Depends(require_public)])
async def replay(body: ReplayRequest, settings: Settings = Depends(get_app_settings)):
    payload = {"cutoff": body.cutoff.isoformat(), "target_dates": [d.isoformat() for d in body.target_dates]}
    return await proxy_to_n8n(
        settings.n8n_replay_webhook_url,
        payload,
        settings.http_timeout_seconds,
        settings.n8n_webhook_token,
    )
