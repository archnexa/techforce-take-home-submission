"""HTTP and PostgreSQL tests for candidate CSV import."""

from pathlib import Path

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.candidate import Candidate


def _import_headers() -> dict[str, str]:
    """Return the configured import-admin credential header."""
    return {"X-Import-Admin-Credential": get_settings().import_admin_credential}


SAMPLE_CSV = Path(__file__).resolve().parents[2] / "candidates_import.csv"
VALID_HEADER = (
    "candidate_id,first_name,last_name,email,phone,region_code,desired_role,"
    "salary_expectation,applied_date,status,source,notes"
)
VALID_ROW = (
    "C-1001,Alicia,Trent,alicia.trent@example.com,555-0100,US-MW,"
    "Full-Stack Engineer,95000,2026-05-14,Active,LinkedIn,ok"
)


def _upload(
    client: TestClient,
    filename: str,
    content: bytes,
    content_type: str,
) -> Response:
    """POST a multipart file to the import endpoint."""
    return client.post(
        "/api/v1/candidates/import",
        files={"file": (filename, content, content_type)},
        headers=_import_headers(),
    )


def test_import_endpoint_loads_sample_csv_and_reports_row_results(
    client: TestClient,
    db_session: Session,
) -> None:
    """The sample import rejects invalid rows, merges duplicates, and stores survivors."""
    with SAMPLE_CSV.open("rb") as handle:
        response = client.post(
            "/api/v1/candidates/import",
            files={"file": ("candidates_import.csv", handle, "text/csv")},
            headers=_import_headers(),
        )

    assert response.status_code == 200
    payload = response.json()
    rejected_rows = {item["row"] for item in payload["rejected"]}

    assert set(payload) == {"imported", "merged", "rejected"}
    assert payload["imported"] + payload["merged"] + len(payload["rejected"]) == 53
    assert payload["merged"] == 3
    assert rejected_rows == {35, 36, 37, 42, 43, 46, 47, 48, 49, 50, 55, 56}

    stored_count = db_session.scalar(select(func.count()).select_from(Candidate))
    assert stored_count == payload["imported"]

    unicode_candidate = db_session.scalars(
        select(Candidate).where(Candidate.candidate_id == "C-1008")
    ).one()
    assert unicode_candidate.first_name == "Nguyễn"
    assert unicode_candidate.last_name == "Thị Hoa"

    injection_candidate = db_session.scalars(
        select(Candidate).where(Candidate.candidate_id == "C-1036")
    ).one()
    assert injection_candidate.last_name == "O'Connor'); DROP TABLE candidates;--"

    table_exists = db_session.scalar(text("SELECT to_regclass('public.candidates')"))
    assert table_exists == "candidates"

    winner = db_session.scalars(
        select(Candidate).where(Candidate.email == "alicia.trent@gmail.com")
    ).one()
    assert winner.candidate_id == "C-1001"

    collision = db_session.scalars(
        select(Candidate).where(Candidate.candidate_id == "C-1010")
    ).one()
    assert collision.email == "sofia.cardenas@hotmail.com"


def test_import_endpoint_rejects_malformed_header(client: TestClient) -> None:
    """A CSV with the wrong header is rejected as a client error."""
    response = _upload(client, "bad.csv", b"id,name\n1,Ada\n", "text/csv")

    assert response.status_code == 400
    assert "header" in response.json()["detail"].lower()


def test_import_endpoint_rejects_missing_file(client: TestClient) -> None:
    """A request without a multipart file is rejected."""
    response = client.post("/api/v1/candidates/import", headers=_import_headers())

    assert response.status_code == 422


def test_import_endpoint_rejects_non_csv_extension(client: TestClient) -> None:
    """A non-CSV filename is rejected as an unsupported media type."""
    response = _upload(client, "candidates.txt", b"not,csv\n", "text/plain")

    assert response.status_code == 415


def test_import_endpoint_rejects_unsupported_content_type(client: TestClient) -> None:
    """A CSV filename with a non-CSV content type is rejected."""
    response = _upload(client, "candidates.csv", b"{}", "application/json")

    assert response.status_code == 415


def test_import_endpoint_rejects_empty_file(client: TestClient) -> None:
    """An empty upload is rejected as a client error."""
    response = _upload(client, "empty.csv", b"", "text/csv")

    assert response.status_code == 400
    assert response.json()["detail"] == "Uploaded CSV is empty"


def test_import_endpoint_rejects_invalid_encoding(client: TestClient) -> None:
    """Non-UTF-8 CSV bytes are rejected without importing rows."""
    response = _upload(client, "latin1.csv", b"\xff\xfe\x00\x00", "text/csv")

    assert response.status_code == 400
    assert "UTF-8" in response.json()["detail"]


def test_import_endpoint_rejects_oversized_file(client: TestClient) -> None:
    """Uploads larger than MAX_UPLOAD_BYTES are rejected."""
    max_bytes = get_settings().max_upload_bytes
    response = _upload(
        client,
        "huge.csv",
        b"a" * (max_bytes + 1),
        "text/csv",
    )

    assert response.status_code == 413


def test_failed_import_does_not_change_persisted_candidates(
    client: TestClient,
    db_session: Session,
) -> None:
    """A malformed follow-up upload leaves a previously committed import intact."""
    first = _upload(
        client,
        "valid.csv",
        f"{VALID_HEADER}\n{VALID_ROW}\n".encode("utf-8"),
        "text/csv",
    )
    assert first.status_code == 200
    assert first.json()["imported"] == 1

    failed = _upload(client, "bad.csv", b"id,name\n1,Ada\n", "text/csv")
    assert failed.status_code == 400

    stored_count = db_session.scalar(select(func.count()).select_from(Candidate))
    assert stored_count == 1
    stored = db_session.scalars(select(Candidate)).one()
    assert stored.candidate_id == "C-1001"
