"""Unit tests for deduplication, merge, and collision rules."""

from datetime import date

from app.models.candidate import Candidate
from app.schemas.candidate_import import CandidateImportRow
from app.services.deduplication import deduplicate_candidates


def _candidate(**overrides: object) -> CandidateImportRow:
    """Build a normalized candidate with valid defaults."""
    values: dict[str, object] = {
        "candidate_id": "C-1001",
        "first_name": "Alicia",
        "last_name": "Trent",
        "email": "alicia.trent@example.com",
        "phone": "555-0100",
        "region_code": "US-MW",
        "desired_role": "Full-Stack Engineer",
        "salary_expectation": 95000,
        "applied_date": date(2026, 5, 14),
        "status": "Active",
        "source": "LinkedIn",
        "notes": None,
    }
    values.update(overrides)
    return CandidateImportRow.model_validate(values)


def test_exact_duplicate_is_merged() -> None:
    """An exact duplicate after normalization is merged, not imported twice."""
    first = _candidate()
    duplicate = _candidate()

    result = deduplicate_candidates([(2, first), (32, duplicate)], existing=[])

    assert len(result.to_insert) == 1
    assert result.merged == 1
    assert result.rejected == []


def test_same_email_keeps_earlier_applied_date() -> None:
    """Same-email conflicts keep the earlier applied_date."""
    earlier = _candidate(
        candidate_id="C-1016",
        email="amara.diallo@example.com",
        applied_date=date(2026, 6, 4),
        first_name="Amara",
    )
    later = _candidate(
        candidate_id="C-1032",
        email="amara.diallo@example.com",
        applied_date=date(2026, 6, 20),
        first_name="A.",
        salary_expectation=110000,
    )

    result = deduplicate_candidates([(17, earlier), (34, later)], existing=[])

    assert result.merged == 1
    assert len(result.to_insert) == 1
    assert result.to_insert[0].candidate_id == "C-1016"
    assert result.to_insert[0].first_name == "Amara"


def test_same_email_and_same_date_keeps_first_row() -> None:
    """When applied dates tie, the earlier CSV line wins."""
    first = _candidate(source="LinkedIn")
    second = _candidate(
        candidate_id="C-1031",
        email="  Alicia.Trent@Example.com ",
        source="Indeed",
        notes="Possible re-application",
    )

    result = deduplicate_candidates([(2, first), (33, second)], existing=[])

    assert result.to_insert[0].candidate_id == "C-1001"
    assert result.to_insert[0].source == "LinkedIn"
    assert result.merged == 1


def test_later_row_with_earlier_applied_date_wins() -> None:
    """A later file row replaces the incumbent when its applied_date is earlier."""
    later_date = _candidate(
        candidate_id="C-2001",
        applied_date=date(2026, 7, 1),
        first_name="Later",
    )
    earlier_date = _candidate(
        candidate_id="C-2002",
        applied_date=date(2026, 6, 1),
        first_name="Earlier",
    )

    result = deduplicate_candidates([(10, later_date), (11, earlier_date)], existing=[])

    assert len(result.to_insert) == 1
    assert result.to_insert[0].candidate_id == "C-2002"
    assert result.merged == 1


def test_candidate_id_collision_is_rejected() -> None:
    """The same candidate_id with a different email is rejected as a collision."""
    first = _candidate(
        candidate_id="C-1010",
        email="sofia.cardenas@example.com",
        first_name="Sofía",
    )
    collision = _candidate(
        candidate_id="C-1010",
        email="becca.storm@example.com",
        first_name="Becca",
        region_code="US-MW",
    )

    result = deduplicate_candidates([(11, first), (55, collision)], existing=[])

    assert len(result.to_insert) == 1
    assert result.to_insert[0].email == "sofia.cardenas@example.com"
    assert result.rejected[0].row == 55
    assert result.rejected[0].reason == "candidate_id collision with row 11"


def _existing_candidate(**overrides: object) -> Candidate:
    """Build a persisted candidate used as a pre-existing database record."""
    values: dict[str, object] = {
        "id": 1,
        "candidate_id": "C-1001",
        "first_name": "Alicia",
        "last_name": "Trent",
        "email": "alicia.trent@example.com",
        "phone": "555-0100",
        "region_code": "US-MW",
        "desired_role": "Full-Stack Engineer",
        "salary_expectation": 95000,
        "applied_date": date(2026, 6, 1),
        "status": "Active",
        "source": "LinkedIn",
        "notes": "ok",
    }
    values.update(overrides)
    return Candidate(**values)


def test_email_winner_candidate_id_change_does_not_drop_later_reuse_of_old_id() -> None:
    """A later valid row that reuses a released candidate_id must be imported or rejected."""
    existing = _existing_candidate()
    email_winner = _candidate(
        candidate_id="C-2000",
        first_name="Winner",
        email="alicia.trent@example.com",
        applied_date=date(2026, 5, 1),
        notes="earlier email winner",
    )
    reused_id = _candidate(
        candidate_id="C-1001",
        first_name="ShouldPersist",
        last_name="Person",
        email="new.person@example.com",
        region_code="US-NE",
        desired_role="Backend Engineer",
        salary_expectation=90000,
        applied_date=date(2026, 5, 2),
        source="Referral",
        notes="reuses freed id",
    )

    result = deduplicate_candidates(
        [(2, email_winner), (3, reused_id)],
        existing=[existing],
    )

    accounted = len(result.to_insert) + len(result.to_update) + result.merged + len(
        result.rejected
    )
    assert accounted >= 2
    assert result.merged + len(result.to_insert) + len(result.rejected) == 2
    assert result.rejected == []
    assert len(result.to_update) == 1
    assert result.to_update[0][0] == 1
    assert result.to_update[0][1].candidate_id == "C-2000"
    assert str(result.to_update[0][1].email) == "alicia.trent@example.com"
    assert [row.candidate_id for row in result.to_insert] == ["C-1001"]
    assert str(result.to_insert[0].email) == "new.person@example.com"
    assert result.to_insert[0].first_name == "ShouldPersist"
