"""Recruiter ORM models."""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Recruiter(Base):
    """Recruiter roster entry used later for region-scoped authorization."""

    __tablename__ = "recruiters"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'recruiter')", name="role_canonical"),
        CheckConstraint("char_length(recruiter_id) > 0", name="recruiter_id_not_empty"),
        CheckConstraint("char_length(email) > 0", name="email_not_empty"),
    )

    recruiter_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    is_global: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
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

    regions: Mapped[list["RecruiterRegion"]] = relationship(
        back_populates="recruiter",
        cascade="all, delete-orphan",
    )


class RecruiterRegion(Base):
    """Normalized recruiter-to-region assignment for later query-layer scoping."""

    __tablename__ = "recruiter_regions"
    __table_args__ = (
        UniqueConstraint(
            "recruiter_id",
            "region_code",
            name="uq_recruiter_regions_assignment",
        ),
        CheckConstraint(
            "region_code IN ('US-MW', 'US-NE', 'US-SE', 'US-W', 'PH-MNL', 'CO-BOG')",
            name="region_code_canonical",
        ),
        Index("ix_recruiter_regions_region_code", "region_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recruiter_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("recruiters.recruiter_id", ondelete="CASCADE"),
        nullable=False,
    )
    region_code: Mapped[str] = mapped_column(String(16), nullable=False)

    recruiter: Mapped[Recruiter] = relationship(back_populates="regions")
