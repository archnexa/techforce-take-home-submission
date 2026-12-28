"""FastAPI dependency providers."""

from collections.abc import Generator

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.session import get_db as get_db_session
from app.services.import_auth import import_admin_credential_matches


def get_app_settings() -> Settings:
    """Provide application settings to route handlers."""
    return get_settings()


def get_db() -> Generator[Session, None, None]:
    """Provide a request-scoped database session."""
    yield from get_db_session()


def require_import_admin(
    x_import_admin_credential: str | None = Header(
        default=None,
        alias="X-Import-Admin-Credential",
    ),
    settings: Settings = Depends(get_app_settings),
) -> None:
    """Reject import requests that lack a valid admin credential.

    Missing and invalid credentials both return HTTP 401. The comparison uses
    the configured environment secret and never falls back to an open import.
    """
    provided = x_import_admin_credential or ""
    if not import_admin_credential_matches(provided, settings.import_admin_credential):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid import admin credential",
            headers={"WWW-Authenticate": "Bearer"},
        )
