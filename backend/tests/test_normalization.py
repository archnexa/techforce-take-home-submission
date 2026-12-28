"""Unit tests for import normalization rules."""

from datetime import date

import pytest

from app.services.normalization import (
    normalize_applied_date,
    normalize_email,
    normalize_region,
    normalize_salary,
    normalize_status,
)


def test_normalize_email_trims_and_lowercases() -> None:
    """Email normalization strips whitespace and lowercases the value."""
    assert normalize_email("  Alicia.Trent@Gmail.com ") == "alicia.trent@gmail.com"


def test_normalize_region_trims_and_uppercases() -> None:
    """Region normalization strips whitespace and uppercases the code."""
    assert normalize_region(" us-mw ") == "US-MW"
    assert normalize_region(" CO-BOG ") == "CO-BOG"


def test_normalize_status_is_case_insensitive_for_canonical_values() -> None:
    """Canonical statuses match regardless of case."""
    assert normalize_status("ACTIVE") == "Active"
    assert normalize_status("screening") == "Screening"


def test_normalize_status_does_not_repair_misspellings() -> None:
    """Unknown or misspelled statuses are left unchanged for later rejection."""
    assert normalize_status("actve") == "actve"
    assert normalize_status("on hold") == "on hold"


def test_normalize_salary_accepts_currency_formatting_and_nulls() -> None:
    """Documented salary cleanup accepts digits and maps negotiable to null."""
    assert normalize_salary("$95,000") == 95000
    assert normalize_salary("97,500") == 97500
    assert normalize_salary("88000") == 88000
    assert normalize_salary("") is None
    assert normalize_salary("negotiable") is None


def test_normalize_salary_rejects_non_numeric_values() -> None:
    """Salary values such as 85k are rejected rather than guessed."""
    with pytest.raises(ValueError, match="salary_expectation is not numeric"):
        normalize_salary("85k")


def test_normalize_applied_date_accepts_documented_formats() -> None:
    """ISO, US slash, and English text-month dates are accepted."""
    assert normalize_applied_date("2026-05-14") == date(2026, 5, 14)
    assert normalize_applied_date("06/30/2026") == date(2026, 6, 30)
    assert normalize_applied_date("14-May-2026") == date(2026, 5, 14)


def test_normalize_applied_date_rejects_impossible_dates() -> None:
    """Impossible calendar dates are rejected."""
    with pytest.raises(ValueError, match="not a valid calendar date"):
        normalize_applied_date("2026-02-30")
