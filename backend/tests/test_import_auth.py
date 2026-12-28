"""HTTP integration tests for admin-only candidate import authorization."""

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
VALID_ROW = (
    "C-1001,Alicia,Trent,alicia.trent@example.com,555-0100,US-MW,"
    "Full-Stack Engineer,95000,2026-05-14,Active,LinkedIn,ok"
)
UPDATED_ROW = (
    "C-1001,Alicia,Trent,alicia.trent@example.com,555-0100,US-MW,"
    "Full-Stack Engineer,99000,2026-05-14,Interviewing,LinkedIn,changed"
)


def _csv(row: str) -> bytes:
    """Build a UTF-8 candidate CSV with one data row."""
    return f"{CSV_HEADER}\n{row}\n".encode("utf-8")


def _upload(
    client: TestClient,
    content: bytes,
    headers: dict[str, str] | None = None,
) -> Response:
    """POST a CSV payload to the import endpoint."""
    return client.post(
        "/api/v1/candidates/import",
        files={"file": ("candidates.csv", content, "text/csv")},
        headers=headers,
    )


def _candidate_count(db_session: Session) -> int:
    """Return the number of persisted candidates."""
    return int(db_session.scalar(select(func.count()).select_from(Candidate)) or 0)


def test_valid_import_admin_credential_allows_import(
    client: TestClient,
    db_session: Session,
) -> None:
    """A matching import-admin credential preserves the existing import contract."""
    response = _upload(
        client,
        _csv(VALID_ROW),
        headers={"X-Import-Admin-Credential": get_settings().import_admin_credential},
    )

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"imported", "merged", "rejected"}
    assert payload["imported"] == 1
    assert payload["merged"] == 0
    assert payload["rejected"] == []
    assert _candidate_count(db_session) == 1


def test_missing_import_admin_credential_returns_401_and_writes_nothing(
    client: TestClient,
    db_session: Session,
) -> None:
    """Import without the admin credential is unauthorized and leaves PostgreSQL unchanged."""
    response = _upload(client, _csv(VALID_ROW))

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid import admin credential"
    assert _candidate_count(db_session) == 0


def test_invalid_import_admin_credential_returns_401_and_writes_nothing(
    client: TestClient,
    db_session: Session,
) -> None:
    """A wrong import-admin credential is unauthorized and leaves PostgreSQL unchanged."""
    response = _upload(
        client,
        _csv(VALID_ROW),
        headers={"X-Import-Admin-Credential": "wrong-import-admin-credential"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid import admin credential"
    assert _candidate_count(db_session) == 0


def test_recruiter_header_cannot_authorize_import(
    client: TestClient,
    db_session: Session,
) -> None:
    """A recruiter identity header is not an import-admin credential."""
    response = _upload(
        client,
        _csv(VALID_ROW),
        headers={"X-Recruiter-Id": "R-101"},
    )

    assert response.status_code == 401
    assert _candidate_count(db_session) == 0


def test_unauthorized_import_cannot_modify_existing_candidates(
    client: TestClient,
    db_session: Session,
) -> None:
    """A rejected import request cannot update a previously persisted candidate."""
    authorized = _upload(
        client,
        _csv(VALID_ROW),
        headers={"X-Import-Admin-Credential": get_settings().import_admin_credential},
    )
    assert authorized.status_code == 200
    assert authorized.json()["imported"] == 1

    unauthorized = _upload(
        client,
        _csv(UPDATED_ROW),
        headers={"X-Import-Admin-Credential": "wrong-import-admin-credential"},
    )

    assert unauthorized.status_code == 401
    stored = db_session.scalars(select(Candidate)).one()
    assert stored.candidate_id == "C-1001"
    assert stored.salary_expectation == 95000
    assert stored.status == "Active"
    assert stored.notes == "ok"
