"""FastAPI application factory and process lifecycle."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config import get_settings
from app.db.init_db import init_db
from app.db.session import dispose_engine, get_session_factory, init_engine
from app.services.recruiter_seed import seed_recruiters_if_empty

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize the database engine on startup and dispose of it on shutdown."""
    settings = get_settings()
    init_engine(settings)
    if settings.init_db_on_startup:
        init_db()
        logger.info("INIT_DB_ON_STARTUP enabled; ensured tables exist")
        session = get_session_factory()()
        try:
            seed_recruiters_if_empty(session, settings.recruiters_csv_path)
        finally:
            session.close()
    try:
        yield
    finally:
        dispose_engine()


def create_app() -> FastAPI:
    """Build the FastAPI application with middleware and routes."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(api_router)
    return application


app = create_app()
