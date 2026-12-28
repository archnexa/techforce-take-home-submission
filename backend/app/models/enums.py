"""Canonical domain enumerations shared by ORM models and Pydantic schemas."""

from enum import StrEnum


class RegionCode(StrEnum):
    """Canonical recruiting region codes from the assessment brief."""

    US_MW = "US-MW"
    US_NE = "US-NE"
    US_SE = "US-SE"
    US_W = "US-W"
    PH_MNL = "PH-MNL"
    CO_BOG = "CO-BOG"


class CandidateStatus(StrEnum):
    """Canonical candidate pipeline statuses.

    These four values are the well-formed statuses observed in the import file.
    Import-time normalization is implemented separately.
    """

    ACTIVE = "Active"
    SCREENING = "Screening"
    INTERVIEWING = "Interviewing"
    WITHDRAWN = "Withdrawn"


class RecruiterRole(StrEnum):
    """Recruiter roster roles."""

    ADMIN = "admin"
    RECRUITER = "recruiter"
