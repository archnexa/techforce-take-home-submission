"""Candidate Pydantic v2 schemas."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import CandidateStatus, RegionCode


class CandidateRead(BaseModel):
    """Public candidate representation for later read APIs."""

    model_config = ConfigDict(from_attributes=True)

    candidate_id: str
    first_name: str
    last_name: str
    email: EmailStr
    phone: str | None = None
    region_code: RegionCode
    desired_role: str
    salary_expectation: int | None = Field(default=None, ge=0)
    applied_date: date
    status: CandidateStatus
    source: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class CandidateListResponse(BaseModel):
    """Paginated candidate list scoped to the calling recruiter."""

    items: list[CandidateRead]
    total: int
    page: int
    page_size: int
