"""Recruiter data access."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.recruiter import Recruiter


def get_recruiter_by_id(session: Session, recruiter_id: str) -> Recruiter | None:
    """Load a recruiter and assigned regions from PostgreSQL."""
    statement = (
        select(Recruiter)
        .options(selectinload(Recruiter.regions))
        .where(Recruiter.recruiter_id == recruiter_id)
    )
    return session.scalars(statement).first()


def count_recruiters(session: Session) -> int:
    """Return the number of recruiter roster rows."""
    return int(session.scalar(select(func.count()).select_from(Recruiter)) or 0)
