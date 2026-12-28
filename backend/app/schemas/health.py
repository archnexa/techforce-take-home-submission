"""Health endpoint schemas."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Liveness and database readiness payload."""

    status: str = Field(description="Overall service status: ok or degraded")
    database: str = Field(description="Database connectivity status: ok or unavailable")
