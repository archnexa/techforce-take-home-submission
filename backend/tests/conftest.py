"""Shared pytest fixtures. Environment is set before the app is imported."""

import os
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "postgresql+psycopg://techforce:techforce@localhost:5432/techforce"
os.environ["TEST_DATABASE_URL"] = (
    "postgresql+psycopg://techforce:techforce@localhost:5432/techforce_test"
)
os.environ["INIT_DB_ON_STARTUP"] = "true"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["RECRUITERS_CSV_PATH"] = "../recruiters.csv"
os.environ["IMPORT_ADMIN_CREDENTIAL"] = "test-import-admin-credential"

from app.config import get_settings
from app.db.session import get_session_factory
from app.main import create_app


@pytest.fixture(scope="session")
def client() -> Generator[TestClient, None, None]:
    """Provide a TestClient bound to the test database."""
    get_settings.cache_clear()
    application = create_app()
    with TestClient(application) as test_client:
        yield test_client


@pytest.fixture
def db_session(client: TestClient) -> Generator[Session, None, None]:
    """Yield a session against the initialized test database and clean tables."""
    session = get_session_factory()()
    try:
        session.execute(text("TRUNCATE recruiter_regions, recruiters, candidates RESTART IDENTITY CASCADE"))
        session.commit()
        yield session
    finally:
        session.close()
