"""Database connectivity checks."""

from sqlalchemy import text
from sqlalchemy.orm import Session


def ping_database(session: Session) -> None:
    """Execute a trivial parameterized-safe statement to verify connectivity."""
    session.execute(text("SELECT 1"))
