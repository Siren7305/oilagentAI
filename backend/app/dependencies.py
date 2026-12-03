"""Request-scoped dependencies.

Everything a route needs is reachable from ``app.state``, which ``create_app``
populates once at startup. Routers therefore stay importable on their own
instead of closing over locals of the factory function.
"""

from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .config import Settings
from .db import session_dependency
from .eia import EIAClient
from .news import GDELTClient
from .services import OilService


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_session(request: Request):
    yield from session_dependency(request.app.state.session_factory)


def get_service(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_app_settings),
) -> OilService:
    return OilService(
        session,
        EIAClient(settings.eia_api_key, settings.http_timeout_seconds),
        GDELTClient(settings.http_timeout_seconds),
    )
