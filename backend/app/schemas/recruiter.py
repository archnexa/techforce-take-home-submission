"""Recruiter Pydantic v2 schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from app.models.enums import RecruiterRole, RegionCode


class RecruiterRegionRead(BaseModel):
    """Assigned canonical region for a recruiter."""

    model_config = ConfigDict(from_attributes=True)

    region_code: RegionCode


class RecruiterRead(BaseModel):
    """Public recruiter representation. Authorization is not implemented yet."""

    model_config = ConfigDict(from_attributes=True)

    recruiter_id: str
    full_name: str
    email: EmailStr
    role: RecruiterRole
    is_global: bool
    regions: list[RecruiterRegionRead]
    created_at: datetime
    updated_at: datetime
