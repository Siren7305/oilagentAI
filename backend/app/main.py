"""Application wiring.

Routes live in :mod:`app.routes`, grouped by audience. This module only builds
the FastAPI instance, publishes shared state and mounts the routers.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import Settings, get_settings
from .db import Base, build_engine, build_session_factory
from .routes import chat, dashboard, integrations, internal, workbench
from .security import InMemoryRateLimiter


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = build_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        Base.metadata.create_all(engine)
        yield

    app = FastAPI(title="Oil Agent API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = build_session_factory(engine)
    app.state.rate_limiter = InMemoryRateLimiter()

    for router in (dashboard.router, integrations.router, workbench.router, chat.router, internal.router):
        app.include_router(router)

    # Mounting "/" last keeps the API routes reachable ahead of the SPA.
    if settings.static_dir and Path(settings.static_dir).is_dir():
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="static")
    return app


app = create_app()
