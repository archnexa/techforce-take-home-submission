"""Regression tests for candidate identity changes during import."""

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.candidate import Candidate

CSV_HEADER = (
    "candidate_id,first_name,last_name,email,phone,region_code,desired_role,"
    "salary_expectation,applied_date,status,source,notes"
)
SEED_ROW = (
    "C-1001,Alicia,Trent,alicia.trent@example.com,555-0100,US-MW,"
    "Full-Stack Engineer,95000,2026-06-01,Active,LinkedIn,ok"
)
EMAIL_WINNER_ROW = (
    "C-2000,Winner,Trent,alicia.trent@example.com,555-0100,US-MW,"
    "Full-Stack Engineer,95000,2026-05-01,Active,LinkedIn,earlier email winner"
)
REUSED_ID_ROW = (
    "C-1001,ShouldPersist,Person,new.person@example.com,555-0101,US-NE,"
    "Backend Engineer,90000,2026-05-02,Active,Referral,reuses freed id"
)


def _csv(*rows: str) -> bytes:
    """Build a UTF-8 candidate CSV from a header and data rows."""
    return (CSV_HEADER + "\n" + "\n".join(rows) + "\n").encode("utf-8")


def _upload(client: TestClient, content: bytes) -> Response:
    """POST a CSV payload to the import endpoint with the admin credential."""
    return client.post(
        "/api/v1/candidates/import",
        files={"file": ("candidates.csv", content, "text/csv")},
        headers={"X-Import-Admin-Credential": get_settings().import_admin_credential},
    )


def test_import_accounts_for_row_that_reuses_candidate_id_after_email_winner(
    client: TestClient,
    db_session: Session,
) -> None:
    """Every valid row is imported, merged, or rejected after a candidate_id rewrite."""
    seeded = _upload(client, _csv(SEED_ROW))
    assert seeded.status_code == 200
    assert seeded.json()["imported"] == 1

    response = _upload(client, _csv(EMAIL_WINNER_ROW, REUSED_ID_ROW))
    assert response.status_code == 200
    payload = response.json()

    assert set(payload) == {"imported", "merged", "rejected"}
    assert payload["imported"] + payload["merged"] + len(payload["rejected"]) == 2
    assert payload["rejected"] == []
    assert payload["imported"] == 1
    assert payload["merged"] == 1

    stored = {
        candidate.candidate_id: candidate
        for candidate in db_session.scalars(select(Candidate)).all()
    }
    assert set(stored) == {"C-1001", "C-2000"}
    assert stored["C-2000"].email == "alicia.trent@example.com"
    assert stored["C-2000"].first_name == "Winner"
    assert stored["C-1001"].email == "new.person@example.com"
    assert stored["C-1001"].first_name == "ShouldPersist"
    assert stored["C-1001"].notes == "reuses freed id"

    emails = [candidate.email for candidate in stored.values()]
    assert len(emails) == len(set(emails))
    assert db_session.scalar(select(func.count()).select_from(Candidate)) == 2
