"""Pydantic v2 schemas for candidate CSV import."""

from datetime import date

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.enums import CandidateStatus, RegionCode
from app.services.normalization import (
    is_canonical_region,
    normalize_applied_date,
    normalize_email,
    normalize_optional_text,
    normalize_region,
    normalize_required_text,
    normalize_salary,
    normalize_status,
)


class CandidateImportRow(BaseModel):
    """Validated and normalized candidate record ready for deduplication."""

    model_config = ConfigDict(extra="forbid")

    candidate_id: str = Field(min_length=1, max_length=32)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=50)
    region_code: RegionCode
    desired_role: str = Field(min_length=1, max_length=120)
    salary_expectation: int | None = Field(default=None, ge=0)
    applied_date: date
    status: CandidateStatus
    source: str = Field(min_length=1, max_length=80)
    notes: str | None = None

    @field_validator("candidate_id", "first_name", "last_name", "desired_role", "source", mode="before")
    @classmethod
    def normalize_required_fields(cls, value: object, info: object) -> str:
        """Trim required text fields and preserve Unicode."""
        field_name = getattr(info, "field_name", "field")
        if value is None:
            raise ValueError(f"{field_name} is missing")
        return normalize_required_text(str(value), str(field_name))

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email_field(cls, value: object) -> str:
        """Normalize email case and surrounding whitespace."""
        if value is None:
            raise ValueError("email is missing")
        return normalize_email(str(value))

    @field_validator("phone", "notes", mode="before")
    @classmethod
    def normalize_optional_fields(cls, value: object) -> str | None:
        """Trim optional text fields. Internal note newlines are preserved."""
        if value is None:
            return None
        return normalize_optional_text(str(value))

    @field_validator("region_code", mode="before")
    @classmethod
    def normalize_region_field(cls, value: object) -> str:
        """Normalize region codes and reject values that are not canonical."""
        if value is None:
            raise ValueError("region_code is missing")
        normalized = normalize_region(str(value))
        if not is_canonical_region(normalized):
            raise ValueError("region_code cannot be normalized to a canonical region")
        return normalized

    @field_validator("status", mode="before")
    @classmethod
    def normalize_status_field(cls, value: object) -> str:
        """Normalize status case and reject unknown statuses."""
        if value is None:
            raise ValueError("status is missing")
        normalized = normalize_status(str(value))
        if normalized not in {status.value for status in CandidateStatus}:
            raise ValueError("status is not a canonical candidate status")
        return normalized

    @field_validator("salary_expectation", mode="before")
    @classmethod
    def normalize_salary_field(cls, value: object) -> int | None:
        """Normalize salary text to an integer or null."""
        if value is None or isinstance(value, int):
            return value
        return normalize_salary(str(value))

    @field_validator("applied_date", mode="before")
    @classmethod
    def normalize_date_field(cls, value: object) -> date:
        """Normalize accepted date formats into a calendar date."""
        if isinstance(value, date):
            return value
        if value is None:
            raise ValueError("applied_date is missing")
        return normalize_applied_date(str(value))


class ImportRejection(BaseModel):
    """A single rejected CSV row."""

    row: int
    reason: str


class ImportReport(BaseModel):
    """Import result returned by the ingestion endpoint."""

    imported: int
    merged: int
    rejected: list[ImportRejection]
