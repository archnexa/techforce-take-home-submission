"""Unit tests for Pydantic import validation."""

from app.schemas.candidate_import import CandidateImportRow
from app.services.csv_parser import ParsedCsvRow
from app.services.validation import validate_parsed_rows


def _row(row_number: int, **overrides: str) -> ParsedCsvRow:
    """Build a parsed CSV row with valid defaults."""
    values = {
        "candidate_id": "C-1001",
        "first_name": "Alicia",
        "last_name": "Trent",
        "email": "alicia.trent@example.com",
        "phone": "555-0100",
        "region_code": "US-MW",
        "desired_role": "Full-Stack Engineer",
        "salary_expectation": "95000",
        "applied_date": "2026-05-14",
        "status": "Active",
        "source": "LinkedIn",
        "notes": "",
    }
    values.update(overrides)
    return ParsedCsvRow(row_number=row_number, values=values, column_count=12)


def test_valid_row_normalizes_email_region_and_status() -> None:
    """A valid row is accepted after documented normalization."""
    accepted, rejected = validate_parsed_rows(
        [
            _row(
                2,
                email="  Alicia.Trent@Gmail.com ",
                region_code="us-mw",
                status="ACTIVE",
                salary_expectation="$95,000",
            )
        ]
    )

    assert rejected == []
    candidate = accepted[0][1]
    assert str(candidate.email) == "alicia.trent@gmail.com"
    assert candidate.region_code.value == "US-MW"
    assert candidate.status.value == "Active"
    assert candidate.salary_expectation == 95000


def test_invalid_email_is_rejected_with_reason() -> None:
    """Invalid emails are rejected and keep the original CSV line number."""
    accepted, rejected = validate_parsed_rows(
        [_row(35, email="tina.holloway.example.com")]
    )

    assert accepted == []
    assert rejected[0].row == 35
    assert "email" in rejected[0].reason


def test_missing_email_is_rejected() -> None:
    """Missing emails are rejected rather than dropped."""
    _, rejected = validate_parsed_rows([_row(37, email="")])

    assert rejected[0].row == 37
    assert "email is missing" in rejected[0].reason


def test_unknown_region_is_rejected() -> None:
    """Regions that cannot be confidently normalized are rejected."""
    _, rejected = validate_parsed_rows([_row(46, region_code="USW")])

    assert "region_code cannot be normalized to a canonical region" in rejected[0].reason


def test_unicode_names_are_preserved() -> None:
    """Unicode names survive validation unchanged."""
    accepted, _ = validate_parsed_rows(
        [_row(9, first_name="Nguyễn", last_name="Thị Hoa")]
    )

    candidate = accepted[0][1]
    assert candidate.first_name == "Nguyễn"
    assert candidate.last_name == "Thị Hoa"


def test_sql_looking_values_are_accepted_as_literal_text() -> None:
    """Injection-like values are treated as ordinary strings."""
    accepted, rejected = validate_parsed_rows(
        [
            _row(
                38,
                last_name="O'Connor'); DROP TABLE candidates;--",
                notes="' OR '1'='1",
            )
        ]
    )

    assert rejected == []
    candidate = accepted[0][1]
    assert candidate.last_name == "O'Connor'); DROP TABLE candidates;--"
    assert candidate.notes == "' OR '1'='1"


def test_candidate_import_row_rejects_impossible_date() -> None:
    """Pydantic validation rejects impossible dates."""
    accepted, rejected = validate_parsed_rows([_row(42, applied_date="2026-02-30")])

    assert accepted == []
    assert "applied_date is not a valid calendar date" in rejected[0].reason
    assert CandidateImportRow.model_fields["applied_date"] is not None
