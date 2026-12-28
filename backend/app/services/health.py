"""Health check service."""

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.repositories.health import ping_database
from app.schemas.health import HealthResponse


def get_health(session: Session) -> HealthResponse:
    """Return service health, including a live database ping."""
    try:
        ping_database(session)
    except SQLAlchemyError:
        return HealthResponse(status="degraded", database="unavailable")
    return HealthResponse(status="ok", database="ok")
