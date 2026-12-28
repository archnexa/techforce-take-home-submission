"""Field normalization for candidate import.

Every mapping here is explicit. Unknown values are rejected by validation
rather than guessed.
"""

from datetime import date, datetime

from app.models.enums import CandidateStatus, RegionCode

_STATUS_BY_CASEFOLD: dict[str, CandidateStatus] = {
    status.value.casefold(): status for status in CandidateStatus
}
_REGION_VALUES: set[str] = {region.value for region in RegionCode}
_ENGLISH_MONTHS: dict[str, int] = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


def normalize_email(value: str | None) -> str:
    """Trim whitespace and lowercase an email address."""
    if value is None:
        raise ValueError("email is missing")
    normalized = value.strip().lower()
    if normalized == "":
        raise ValueError("email is missing")
    return normalized


def normalize_region(value: str | None) -> str:
    """Trim and uppercase a region code. Unknown codes stay unchanged for rejection."""
    if value is None:
        raise ValueError("region_code is missing")
    normalized = value.strip().upper()
    if normalized == "":
        raise ValueError("region_code is missing")
    return normalized


def is_canonical_region(value: str) -> bool:
    """Return True when a normalized region is in the canonical set."""
    return value in _REGION_VALUES


def normalize_status(value: str | None) -> str:
    """Trim status text and map case-insensitive canonical values.

    Misspellings such as ``actve`` are not repaired.
    """
    if value is None:
        raise ValueError("status is missing")
    stripped = value.strip()
    if stripped == "":
        raise ValueError("status is missing")
    canonical = _STATUS_BY_CASEFOLD.get(stripped.casefold())
    if canonical is None:
        return stripped
    return canonical.value


def normalize_salary(value: str | None) -> int | None:
    """Convert salary text to an integer or null.

    Rules:
    - empty or ``negotiable`` becomes null
    - ``$``, thousands commas, and surrounding whitespace are stripped
    - remaining digits become a non-negative integer
    - any other value, including ``85k``, is rejected
    """
    if value is None:
        return None
    stripped = value.strip()
    if stripped == "" or stripped.casefold() == "negotiable":
        return None

    cleaned = stripped.replace("$", "").replace(",", "").strip()
    if cleaned.isdigit():
        return int(cleaned)
    raise ValueError("salary_expectation is not numeric")


def normalize_applied_date(value: str | None) -> date:
    """Parse accepted date formats and reject impossible calendar dates.

    Accepted formats:
    - YYYY-MM-DD
    - MM/DD/YYYY
    - DD-Mon-YYYY with English month abbreviations
    """
    if value is None:
        raise ValueError("applied_date is missing")
    stripped = value.strip()
    if stripped == "":
        raise ValueError("applied_date is missing")

    parsed = (
        _parse_iso_date(stripped)
        or _parse_us_slash_date(stripped)
        or _parse_text_month_date(stripped)
    )
    if parsed is None:
        raise ValueError("applied_date format is not supported")
    return parsed


def normalize_optional_text(value: str | None) -> str | None:
    """Trim optional text and convert empty strings to null. Preserve Unicode."""
    if value is None:
        return None
    stripped = value.strip()
    if stripped == "":
        return None
    return stripped


def normalize_required_text(value: str | None, field_name: str) -> str:
    """Trim a required text field and reject empty values. Preserve Unicode."""
    if value is None:
        raise ValueError(f"{field_name} is missing")
    stripped = value.strip()
    if stripped == "":
        raise ValueError(f"{field_name} is missing")
    return stripped


def _parse_iso_date(value: str) -> date | None:
    """Parse YYYY-MM-DD, returning None when the shape does not match."""
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        if _looks_like_iso_date(value):
            raise ValueError("applied_date is not a valid calendar date") from None
        return None


def _parse_us_slash_date(value: str) -> date | None:
    """Parse MM/DD/YYYY, returning None when the shape does not match."""
    try:
        return datetime.strptime(value, "%m/%d/%Y").date()
    except ValueError:
        if _looks_like_slash_date(value):
            raise ValueError("applied_date is not a valid calendar date") from None
        return None


def _parse_text_month_date(value: str) -> date | None:
    """Parse DD-Mon-YYYY using English month abbreviations only."""
    parts = value.split("-")
    if len(parts) != 3:
        return None
    day_text, month_text, year_text = parts
    if not (day_text.isdigit() and year_text.isdigit() and month_text.isalpha()):
        return None
    month = _ENGLISH_MONTHS.get(month_text.casefold())
    if month is None:
        raise ValueError("applied_date format is not supported")
    try:
        return date(int(year_text), month, int(day_text))
    except ValueError as exc:
        raise ValueError("applied_date is not a valid calendar date") from exc


def _looks_like_iso_date(value: str) -> bool:
    """Return True for strings shaped like YYYY-MM-DD."""
    parts = value.split("-")
    return (
        len(parts) == 3
        and len(parts[0]) == 4
        and parts[0].isdigit()
        and parts[1].isdigit()
        and parts[2].isdigit()
    )


def _looks_like_slash_date(value: str) -> bool:
    """Return True for strings shaped like MM/DD/YYYY."""
    parts = value.split("/")
    return len(parts) == 3 and all(part.isdigit() for part in parts)
