"""PostgreSQL constraint tests for candidate and recruiter models."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.models.recruiter import Recruiter, RecruiterRegion


def _candidate(**overrides: object) -> Candidate:
    """Build a valid candidate row, with optional field overrides."""
    values: dict[str, object] = {
        "candidate_id": "C-1001",
        "first_name": "Alicia",
        "last_name": "Trent",
        "email": "alicia.trent@example.com",
        "phone": "+1 734 555 0142",
        "region_code": "US-MW",
        "desired_role": "Full-Stack Engineer",
        "salary_expectation": 95000,
        "applied_date": date(2026, 5, 14),
        "status": "Active",
        "source": "LinkedIn",
        "notes": "Strong React portfolio",
    }
    values.update(overrides)
    return Candidate(**values)


def test_candidate_persists_unicode_name(db_session: Session) -> None:
    """Unicode names are stored and reloaded without mangling."""
    db_session.add(
        _candidate(
            candidate_id="C-1008",
            first_name="Nguyễn",
            last_name="Thị Hoa",
            email="hoa.nguyen@example.com",
            region_code="PH-MNL",
        )
    )
    db_session.commit()

    stored = db_session.scalars(
        select(Candidate).where(Candidate.candidate_id == "C-1008")
    ).one()
    assert stored.first_name == "Nguyễn"
    assert stored.last_name == "Thị Hoa"


def test_candidate_id_must_be_unique(db_session: Session) -> None:
    """Duplicate candidate_id values are rejected by the database."""
    db_session.add(_candidate())
    db_session.commit()

    db_session.add(_candidate(email="other.person@example.com"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_candidate_email_must_be_unique(db_session: Session) -> None:
    """Duplicate emails are rejected by the database."""
    db_session.add(_candidate())
    db_session.commit()

    db_session.add(_candidate(candidate_id="C-1002"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_candidate_region_must_be_canonical(db_session: Session) -> None:
    """Unknown region codes are rejected by a check constraint."""
    db_session.add(_candidate(region_code="ZZ-99"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_candidate_status_must_be_canonical(db_session: Session) -> None:
    """Unknown statuses are rejected by a check constraint."""
    db_session.add(_candidate(status="on hold"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_recruiter_region_assignment_is_unique(db_session: Session) -> None:
    """A recruiter cannot be assigned the same region twice."""
    recruiter = Recruiter(
        recruiter_id="R-102",
        full_name="Caleb Nguyen",
        email="caleb.nguyen@example.com",
        role="recruiter",
        is_global=False,
    )
    db_session.add(recruiter)
    db_session.flush()
    db_session.add(RecruiterRegion(recruiter_id="R-102", region_code="US-MW"))
    db_session.commit()

    db_session.add(RecruiterRegion(recruiter_id="R-102", region_code="US-MW"))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
