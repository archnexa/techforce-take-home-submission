"""Candidate ORM model."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Candidate(Base):
    """Persisted candidate record after validation and normalization."""

    __tablename__ = "candidates"
    __table_args__ = (
        CheckConstraint(
            "region_code IN ('US-MW', 'US-NE', 'US-SE', 'US-W', 'PH-MNL', 'CO-BOG')",
            name="region_code_canonical",
        ),
        CheckConstraint(
            "status IN ('Active', 'Screening', 'Interviewing', 'Withdrawn')",
            name="status_canonical",
        ),
        CheckConstraint(
            "salary_expectation IS NULL OR salary_expectation >= 0",
            name="salary_non_negative",
        ),
        CheckConstraint("char_length(email) > 0", name="email_not_empty"),
        CheckConstraint("char_length(candidate_id) > 0", name="candidate_id_not_empty"),
        Index("ix_candidates_region_code_status", "region_code", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    candidate_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    region_code: Mapped[str] = mapped_column(String(16), nullable=False)
    desired_role: Mapped[str] = mapped_column(String(120), nullable=False)
    salary_expectation: Mapped[int | None] = mapped_column(Integer, nullable=True)
    applied_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(String(80), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
