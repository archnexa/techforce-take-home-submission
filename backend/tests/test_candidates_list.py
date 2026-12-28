"""HTTP tests for scoped candidate listing and authorization."""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.services.recruiter_seed import seed_recruiters_if_empty


def _candidate(**overrides: object) -> Candidate:
    """Build a persisted candidate with valid defaults."""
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
    return Candidate(**values)


def _seed_scope_fixture(db_session: Session) -> None:
    """Insert recruiters and candidates in distinct regions."""
    seed_recruiters_if_empty(db_session, "../recruiters.csv")
    db_session.add_all(
        [
            _candidate(),
            _candidate(
                candidate_id="C-1008",
                first_name="Nguyễn",
                last_name="Thị Hoa",
                email="hoa.nguyen@example.com",
                region_code="PH-MNL",
                desired_role="Frontend Engineer",
            ),
            _candidate(
                candidate_id="C-1016",
                first_name="Amara",
                last_name="Diallo",
                email="amara.diallo@example.com",
                region_code="US-NE",
            ),
            _candidate(
                candidate_id="C-1009",
                first_name="Peter",
                last_name="Vance",
                email="p.vance@example.com",
                region_code="US-W",
                status="Interviewing",
            ),
        ]
    )
    db_session.commit()


def test_unknown_recruiter_receives_403(
    client: TestClient,
    db_session: Session,
) -> None:
    """Unknown recruiter IDs are forbidden rather than returned as an empty list."""
    _seed_scope_fixture(db_session)

    response = client.get("/api/v1/candidates", headers={"X-Recruiter-Id": "R-999"})

    assert response.status_code == 403


def test_missing_recruiter_header_receives_403(
    client: TestClient,
    db_session: Session,
) -> None:
    """A missing recruiter header is treated as an unknown recruiter."""
    _seed_scope_fixture(db_session)

    response = client.get("/api/v1/candidates")

    assert response.status_code == 403


def test_recruiter_cannot_retrieve_candidates_outside_assigned_regions(
    client: TestClient,
    db_session: Session,
) -> None:
    """Caleb can see US-MW and US-NE candidates and cannot see PH-MNL or US-W."""
    _seed_scope_fixture(db_session)

    response = client.get("/api/v1/candidates", headers={"X-Recruiter-Id": "R-102"})

    assert response.status_code == 200
    payload = response.json()
    candidate_ids = {item["candidate_id"] for item in payload["items"]}
    regions = {item["region_code"] for item in payload["items"]}

    assert payload["total"] == 2
    assert candidate_ids == {"C-1001", "C-1016"}
    assert regions <= {"US-MW", "US-NE"}
    assert "C-1008" not in candidate_ids
    assert "C-1009" not in candidate_ids


def test_admin_can_retrieve_candidates_across_regions(
    client: TestClient,
    db_session: Session,
) -> None:
    """An admin with global visibility can see candidates from every region."""
    _seed_scope_fixture(db_session)

    response = client.get("/api/v1/candidates", headers={"X-Recruiter-Id": "R-101"})

    assert response.status_code == 200
    payload = response.json()
    candidate_ids = {item["candidate_id"] for item in payload["items"]}

    assert payload["total"] == 4
    assert candidate_ids == {"C-1001", "C-1008", "C-1016", "C-1009"}


def test_search_and_status_cannot_bypass_region_scope(
    client: TestClient,
    db_session: Session,
) -> None:
    """Search hits outside the recruiter's regions are excluded by the scoped query."""
    _seed_scope_fixture(db_session)

    search_response = client.get(
        "/api/v1/candidates",
        params={"search": "Nguyễn"},
        headers={"X-Recruiter-Id": "R-102"},
    )
    status_response = client.get(
        "/api/v1/candidates",
        params={"status": "Interviewing"},
        headers={"X-Recruiter-Id": "R-102"},
    )

    assert search_response.status_code == 200
    assert search_response.json()["total"] == 0
    assert search_response.json()["items"] == []
    assert status_response.status_code == 200
    assert status_response.json()["total"] == 0


def test_pagination_total_uses_the_same_region_scope(
    client: TestClient,
    db_session: Session,
) -> None:
    """Page size limits SQL results while total remains the scoped count."""
    _seed_scope_fixture(db_session)

    response = client.get(
        "/api/v1/candidates",
        params={"page": 1, "page_size": 1},
        headers={"X-Recruiter-Id": "R-102"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    assert payload["page"] == 1
    assert payload["page_size"] == 1
    assert len(payload["items"]) == 1
    assert payload["items"][0]["region_code"] in {"US-MW", "US-NE"}
