"""HTTP tests that prove remaining business rules against PostgreSQL."""

from pathlib import Path

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.candidate import Candidate
from app.services.recruiter_seed import seed_recruiters_if_empty

CSV_HEADER = (
    "candidate_id,first_name,last_name,email,phone,region_code,desired_role,"
    "salary_expectation,applied_date,status,source,notes"
)
SAMPLE_CSV = Path(__file__).resolve().parents[2] / "candidates_import.csv"


def _csv(*rows: str) -> bytes:
    """Build a UTF-8 candidate CSV from a header and data rows."""
    return (CSV_HEADER + "\n" + "\n".join(rows) + "\n").encode("utf-8")


def _upload(client: TestClient, content: bytes) -> Response:
    """POST a CSV payload to the import endpoint."""
    return client.post(
        "/api/v1/candidates/import",
        files={"file": ("candidates.csv", content, "text/csv")},
        headers={"X-Import-Admin-Credential": get_settings().import_admin_credential},
    )


def _list(
    client: TestClient,
    recruiter_id: str,
    **params: str | int,
) -> Response:
    """GET candidates as a specific recruiter."""
    return client.get(
        "/api/v1/candidates",
        params=params,
        headers={"X-Recruiter-Id": recruiter_id},
    )


def _seed_recruiters(db_session: Session) -> None:
    """Load the real recruiter roster into the test database."""
    seed_recruiters_if_empty(db_session, "../recruiters.csv")


def _items_by_id(response: Response) -> dict[str, dict[str, object]]:
    """Index a candidate list response by candidate_id."""
    return {item["candidate_id"]: item for item in response.json()["items"]}


def test_http_import_persists_normalized_email_region_status_and_dates(
    client: TestClient,
    db_session: Session,
) -> None:
    """Normalization rules are proven by importing over HTTP and reading PostgreSQL."""
    _seed_recruiters(db_session)
    response = _upload(
        client,
        _csv(
            "C-1042,Gordon,Ferris,  Gordon.Ferris@Example.com ,555-0149,us-mw,"
            "Full-Stack Engineer,88000,2026-07-01,ACTIVE,LinkedIn,Lowercase region",
            "C-1043,Lucía,Pardo,lucia.pardo@example.com,555-0195, CO-BOG ,"
            "Backend Engineer,68000,06/30/2026,Active,Referral,Whitespace region",
            "C-1039,Yara,Abadi,yara.abadi@example.com,555-0128,US-NE,"
            "Backend Engineer,104000,14-May-2026,Screening,Referral,Text-format date",
        ),
    )

    assert response.status_code == 200
    assert response.json()["imported"] == 3
    assert response.json()["rejected"] == []

    stored = {
        candidate.candidate_id: candidate
        for candidate in db_session.scalars(select(Candidate)).all()
    }
    assert stored["C-1042"].email == "gordon.ferris@example.com"
    assert stored["C-1042"].region_code == "US-MW"
    assert stored["C-1042"].status == "Active"
    assert stored["C-1043"].region_code == "CO-BOG"
    assert stored["C-1043"].applied_date.isoformat() == "2026-06-30"
    assert stored["C-1039"].applied_date.isoformat() == "2026-05-14"

    listed = _list(client, "R-101", page=1, page_size=20)
    items = _items_by_id(listed)
    assert items["C-1042"]["email"] == "gordon.ferris@example.com"
    assert items["C-1042"]["region_code"] == "US-MW"
    assert items["C-1042"]["status"] == "Active"
    assert items["C-1043"]["first_name"] == "Lucía"
    assert items["C-1043"]["applied_date"] == "2026-06-30"
    assert items["C-1039"]["applied_date"] == "2026-05-14"


def test_http_import_rejects_invalid_status_and_does_not_persist(
    client: TestClient,
    db_session: Session,
) -> None:
    """Misspelled and unknown statuses are rejected over HTTP and stay out of PostgreSQL."""
    response = _upload(
        client,
        _csv(
            "C-1047,Renee,Ashford,renee.ashford@example.com,555-0130,US-SE,"
            "Backend Engineer,91000,2026-07-08,actve,LinkedIn,Misspelled status",
            "C-1048,Victor,Hale,victor.hale@example.com,555-0159,US-NE,"
            "DevOps Engineer,99000,2026-07-09,on hold,Referral,Status not in enum",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 0
    assert [item["row"] for item in payload["rejected"]] == [2, 3]
    assert all(
        "status is not a canonical candidate status" in item["reason"]
        for item in payload["rejected"]
    )
    assert db_session.scalar(select(func.count()).select_from(Candidate)) == 0


def test_http_same_email_case_and_whitespace_are_merged(
    client: TestClient,
    db_session: Session,
) -> None:
    """Email case and whitespace differences collapse to one PostgreSQL row."""
    response = _upload(
        client,
        _csv(
            "C-1001,Alicia,Trent,alicia.trent@example.com,555-0100,US-MW,"
            "Full-Stack Engineer,95000,2026-05-14,Active,LinkedIn,Strong React portfolio",
            "C-1031,Alicia,Trent,  Alicia.Trent@Example.com ,555-0100,US-MW,"
            "Full-Stack Engineer,95000,2026-05-14,Active,Indeed,Possible re-application",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 1
    assert payload["merged"] == 1
    stored = db_session.scalars(select(Candidate)).one()
    assert stored.candidate_id == "C-1001"
    assert stored.email == "alicia.trent@example.com"
    assert stored.source == "LinkedIn"


def test_http_reimport_merges_against_existing_postgres_row(
    client: TestClient,
    db_session: Session,
) -> None:
    """A later HTTP import merges into the existing PostgreSQL candidate."""
    first = _upload(
        client,
        _csv(
            "C-1016,Amara,Diallo,amara.diallo@example.com,555-0116,US-NE,"
            "Full-Stack Engineer,108000,2026-06-04,Active,Referral,original"
        ),
    )
    second = _upload(
        client,
        _csv(
            "C-1032,A.,Diallo,amara.diallo@example.com,555-9999,US-NE,"
            "Full-Stack Engineer,110000,2026-06-20,Active,Indeed,later duplicate"
        ),
    )

    assert first.status_code == 200
    assert first.json()["imported"] == 1
    assert second.status_code == 200
    assert second.json()["imported"] == 0
    assert second.json()["merged"] == 1

    stored = db_session.scalars(select(Candidate)).one()
    assert stored.candidate_id == "C-1016"
    assert stored.first_name == "Amara"
    assert stored.salary_expectation == 108000


def test_http_list_returns_unicode_names_from_postgres(
    client: TestClient,
    db_session: Session,
) -> None:
    """Unicode names imported over HTTP are returned unchanged by the list API."""
    _seed_recruiters(db_session)
    imported = _upload(
        client,
        _csv(
            "C-1008,Nguyễn,Thị Hoa,hoa.nguyen@example.com,555-0108,PH-MNL,"
            "Frontend Engineer,48000,2026-05-25,Interviewing,Referral,unicode",
            "C-1015,Jürgen,Müller,jurgen.mueller@example.com,555-0115,US-NE,"
            "Backend Engineer,105000,2026-06-03,Active,LinkedIn,unicode",
        ),
    )
    assert imported.json()["imported"] == 2

    admin = _list(client, "R-101", page=1, page_size=20)
    items = _items_by_id(admin)
    assert items["C-1008"]["first_name"] == "Nguyễn"
    assert items["C-1008"]["last_name"] == "Thị Hoa"
    assert items["C-1015"]["first_name"] == "Jürgen"
    assert items["C-1015"]["last_name"] == "Müller"


def test_http_search_treats_injection_text_as_literal_and_stays_scoped(
    client: TestClient,
    db_session: Session,
) -> None:
    """Search parameters are bound literals and cannot widen recruiter scope."""
    _seed_recruiters(db_session)
    imported = _upload(
        client,
        _csv(
            "C-1036,Robert,O'Connor'); DROP TABLE candidates;--,robert.oconnor@example.com,"
            "555-0136,US-NE,Full-Stack Engineer,101000,2026-06-26,Active,LinkedIn,probe",
            "C-1008,Nguyễn,Thị Hoa,hoa.nguyen@example.com,555-0108,PH-MNL,"
            "Frontend Engineer,48000,2026-05-25,Interviewing,Referral,unicode",
        ),
    )
    assert imported.json()["imported"] == 2

    injection_search = _list(client, "R-101", search="' OR '1'='1", page=1, page_size=20)
    name_search = _list(client, "R-102", search="O'Connor", page=1, page_size=20)
    hidden_search = _list(client, "R-102", search="Nguyễn", page=1, page_size=20)

    assert injection_search.status_code == 200
    assert injection_search.json()["total"] == 0
    assert injection_search.json()["items"] == []

    assert name_search.status_code == 200
    assert name_search.json()["total"] == 1
    assert name_search.json()["items"][0]["candidate_id"] == "C-1036"
    assert (
        name_search.json()["items"][0]["last_name"]
        == "O'Connor'); DROP TABLE candidates;--"
    )

    assert hidden_search.status_code == 200
    assert hidden_search.json()["total"] == 0
    assert db_session.scalar(text("SELECT to_regclass('public.candidates')")) == "candidates"


def test_sample_csv_import_then_http_lists_enforce_region_scope(
    client: TestClient,
    db_session: Session,
) -> None:
    """The real sample file is imported over HTTP and listed through scoped recruiter views."""
    _seed_recruiters(db_session)
    with SAMPLE_CSV.open("rb") as handle:
        imported = client.post(
            "/api/v1/candidates/import",
            files={"file": ("candidates_import.csv", handle, "text/csv")},
            headers={"X-Import-Admin-Credential": get_settings().import_admin_credential},
        )

    assert imported.status_code == 200
    report = imported.json()
    assert report["imported"] + report["merged"] + len(report["rejected"]) == 53
    stored_count = db_session.scalar(select(func.count()).select_from(Candidate))
    assert stored_count == report["imported"]

    admin = _list(client, "R-101", page=1, page_size=100)
    caleb = _list(client, "R-102", page=1, page_size=100)
    marisol = _list(client, "R-103", page=1, page_size=100)

    assert admin.status_code == 200
    assert caleb.status_code == 200
    assert marisol.status_code == 200
    assert admin.json()["total"] == report["imported"]
    assert caleb.json()["total"] < admin.json()["total"]
    assert marisol.json()["total"] < admin.json()["total"]

    caleb_regions = {item["region_code"] for item in caleb.json()["items"]}
    marisol_regions = {item["region_code"] for item in marisol.json()["items"]}
    admin_ids = {item["candidate_id"] for item in admin.json()["items"]}
    caleb_ids = {item["candidate_id"] for item in caleb.json()["items"]}
    marisol_ids = {item["candidate_id"] for item in marisol.json()["items"]}

    assert caleb_regions <= {"US-MW", "US-NE"}
    assert marisol_regions <= {"PH-MNL", "CO-BOG"}
    assert caleb_ids.isdisjoint(marisol_ids)
    assert caleb_ids | marisol_ids <= admin_ids
    assert "C-1008" in admin_ids
    assert "C-1008" not in caleb_ids
    assert "C-1008" in marisol_ids
    assert "C-1001" in caleb_ids
    assert "C-1001" not in marisol_ids

    unicode_row = next(
        item for item in admin.json()["items"] if item["candidate_id"] == "C-1008"
    )
    assert unicode_row["first_name"] == "Nguyễn"
    assert unicode_row["last_name"] == "Thị Hoa"
