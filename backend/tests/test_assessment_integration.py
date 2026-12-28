"""PostgreSQL HTTP integration tests for assessment business rules."""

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


def _candidate_count(db_session: Session) -> int:
    """Return the number of persisted candidates."""
    return int(db_session.scalar(select(func.count()).select_from(Candidate)) or 0)


def test_exact_duplicate_candidates_are_merged_in_postgres(
    client: TestClient,
    db_session: Session,
) -> None:
    """An exact duplicate CSV row is stored once and counted as merged."""
    row = (
        "C-1004,Daniel,Okafor,daniel.okafor@example.com,312-555-0110,US-MW,"
        "Full-Stack Engineer,\"97,500\",2026-05-19,Active,LinkedIn,Has FastAPI production exp"
    )
    response = _upload(client, _csv(row, row))

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 1
    assert payload["merged"] == 1
    assert payload["rejected"] == []
    assert _candidate_count(db_session) == 1

    stored = db_session.scalars(
        select(Candidate).where(Candidate.candidate_id == "C-1004")
    ).one()
    assert stored.email == "daniel.okafor@example.com"
    assert stored.salary_expectation == 97500


def test_same_email_different_details_keeps_documented_winner(
    client: TestClient,
    db_session: Session,
) -> None:
    """Same-email conflicts persist only the earlier applied_date winner."""
    response = _upload(
        client,
        _csv(
            "C-1016,Amara,Diallo,amara.diallo@example.com,917-555-0125,US-NE,"
            "Full-Stack Engineer,\"$108,000\",2026-06-04,Active,Referral,",
            "C-1032,A.,Diallo,amara.diallo@example.com,917-555-9999,US-NE,"
            "Full-Stack Engineer,\"$110,000\",2026-06-20,Active,Indeed,Which record wins?",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 1
    assert payload["merged"] == 1
    assert payload["rejected"] == []

    stored = db_session.scalars(select(Candidate)).one()
    assert stored.candidate_id == "C-1016"
    assert stored.first_name == "Amara"
    assert stored.salary_expectation == 108000
    assert stored.applied_date.isoformat() == "2026-06-04"


def test_invalid_email_is_rejected_and_not_persisted(
    client: TestClient,
    db_session: Session,
) -> None:
    """Invalid emails are reported with a reason and never written to PostgreSQL."""
    response = _upload(
        client,
        _csv(
            "C-1034,Tina,Holloway,tina.holloway.example.com,813-555-0119,US-SE,"
            "QA Engineer,76000,2026-06-25,Screening,Indeed,No @ in email",
            "C-1035,Bo,Lindqvist,,312-555-0177,US-MW,"
            "Data Engineer,98000,2026-06-26,Active,Referral,Email missing entirely",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 0
    assert payload["merged"] == 0
    assert [item["row"] for item in payload["rejected"]] == [2, 3]
    assert "email" in payload["rejected"][0]["reason"]
    assert "email is missing" in payload["rejected"][1]["reason"]
    assert _candidate_count(db_session) == 0


def test_invalid_region_is_rejected_and_not_persisted(
    client: TestClient,
    db_session: Session,
) -> None:
    """Regions that cannot be confidently normalized are rejected."""
    response = _upload(
        client,
        _csv(
            "C-1044,Wesley,Trần,wesley.tran@example.com,714-555-0186,USW,"
            "Frontend Engineer,98000,2026-07-02,Active,Indeed,Missing hyphen in region",
            "C-1045,Ingrid,Solberg,ingrid.solberg@example.com,651-555-0113,ZZ-99,"
            "Data Engineer,99000,2026-07-06,Active,LinkedIn,Region not in reference list",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 0
    assert len(payload["rejected"]) == 2
    assert all(
        "region_code cannot be normalized to a canonical region" in item["reason"]
        for item in payload["rejected"]
    )
    assert _candidate_count(db_session) == 0


def test_invalid_date_is_rejected_and_not_persisted(
    client: TestClient,
    db_session: Session,
) -> None:
    """Impossible and missing dates are rejected with row-level reasons."""
    response = _upload(
        client,
        _csv(
            "C-1040,Cole,Ramsey,cole.ramsey@example.com,904-555-0152,US-SE,"
            "Full-Stack Engineer,90000,2026-02-30,Active,Indeed,Impossible calendar date",
            "C-1041,Petra,Novak,petra.novak@example.com,602-555-0197,US-W,"
            "QA Engineer,80000,,Active,Careers page,Date missing",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 0
    reasons = {item["row"]: item["reason"] for item in payload["rejected"]}
    assert "applied_date is not a valid calendar date" in reasons[2]
    assert "applied_date is missing" in reasons[3]
    assert _candidate_count(db_session) == 0


def test_salary_handling_persists_numeric_or_null_and_rejects_85k(
    client: TestClient,
    db_session: Session,
) -> None:
    """Salary cleanup stores integers or null and rejects undocumented formats."""
    response = _upload(
        client,
        _csv(
            "C-2001,Ada,Lovelace,ada.lovelace@example.com,555-0101,US-MW,"
            "Full-Stack Engineer,\"$95,000\",2026-05-14,Active,LinkedIn,currency",
            "C-2002,Alan,Turing,alan.turing@example.com,555-0102,US-MW,"
            "Backend Engineer,negotiable,2026-05-15,Active,Referral,unknown salary",
            "C-2003,Grace,Hopper,grace.hopper@example.com,555-0103,US-MW,"
            "Data Engineer,,2026-05-16,Active,Indeed,empty salary",
            "C-2004,Barry,Quill,barry.quill@example.com,555-0104,US-MW,"
            "Full-Stack Engineer,85k,2026-07-07,ACTIVE,Indeed,salary as 85k",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 3
    assert payload["merged"] == 0
    assert len(payload["rejected"]) == 1
    assert payload["rejected"][0]["row"] == 5
    assert "salary_expectation is not numeric" in payload["rejected"][0]["reason"]

    stored = {
        candidate.candidate_id: candidate.salary_expectation
        for candidate in db_session.scalars(select(Candidate)).all()
    }
    assert stored == {"C-2001": 95000, "C-2002": None, "C-2003": None}


def test_candidate_id_collision_is_rejected_and_first_record_kept(
    client: TestClient,
    db_session: Session,
) -> None:
    """The same candidate_id with a different email is rejected as a collision."""
    response = _upload(
        client,
        _csv(
            "C-1010,Sofía,Cárdenas,sofia.cardenas@example.com,310-555-0148,CO-BOG,"
            "Backend Engineer,70000,2026-05-27,Screening,Referral,",
            "C-1010,Becca,Storm,becca.storm@example.com,414-555-0176,US-MW,"
            "QA Engineer,74000,2026-07-14,Active,Indeed,ID collision",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 1
    assert payload["merged"] == 0
    assert payload["rejected"] == [
        {"row": 3, "reason": "candidate_id collision with row 2"}
    ]

    stored = db_session.scalars(select(Candidate)).one()
    assert stored.candidate_id == "C-1010"
    assert stored.email == "sofia.cardenas@example.com"
    assert stored.first_name == "Sofía"
    assert stored.last_name == "Cárdenas"


def test_sql_injection_like_csv_values_are_stored_as_literals(
    client: TestClient,
    db_session: Session,
) -> None:
    """Hostile CSV text is persisted and returned as data; tables remain intact."""
    _seed_recruiters(db_session)
    response = _upload(
        client,
        _csv(
            "C-1036,Robert,O'Connor'); DROP TABLE candidates;--,robert.oconnor@example.com,"
            "508-555-0121,US-NE,Full-Stack Engineer,101000,2026-06-26,Active,LinkedIn,"
            "Classic injection probe in last_name",
            "C-1037,Dana,Whitlock,dana.whitlock@example.com,702-555-0163,US-W,"
            "Frontend Engineer,87000,2026-06-29,Active,Indeed,' OR '1'='1",
        ),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["imported"] == 2
    assert payload["rejected"] == []

    listed = _list(client, "R-101", page=1, page_size=20)
    assert listed.status_code == 200
    items = {item["candidate_id"]: item for item in listed.json()["items"]}
    assert items["C-1036"]["last_name"] == "O'Connor'); DROP TABLE candidates;--"
    assert items["C-1037"]["notes"] == "' OR '1'='1"

    assert db_session.scalar(text("SELECT to_regclass('public.candidates')")) == "candidates"
    assert db_session.scalar(text("SELECT to_regclass('public.recruiters')")) == "recruiters"
    assert _candidate_count(db_session) == 2


def test_unknown_recruiter_returns_403(client: TestClient, db_session: Session) -> None:
    """Unknown recruiter IDs receive HTTP 403 from the real authorization path."""
    _seed_recruiters(db_session)

    response = _list(client, "R-999")

    assert response.status_code == 403
    assert response.json()["detail"] == "Unknown recruiter"


def test_recruiter_cannot_access_an_unauthorized_region(
    client: TestClient,
    db_session: Session,
) -> None:
    """Caleb cannot retrieve a PH-MNL candidate that Marisol can see."""
    _seed_recruiters(db_session)
    imported = _upload(
        client,
        _csv(
            "C-1001,Alicia,Trent,alicia.trent@example.com,555-0100,US-MW,"
            "Full-Stack Engineer,95000,2026-05-14,Active,LinkedIn,ok",
            "C-1008,Nguyễn,Thị Hoa,hoa.nguyen@example.com,555-0108,PH-MNL,"
            "Frontend Engineer,48000,2026-05-25,Interviewing,Referral,unicode",
        ),
    )
    assert imported.status_code == 200
    assert imported.json()["imported"] == 2

    caleb = _list(client, "R-102", page=1, page_size=20)
    marisol = _list(client, "R-103", page=1, page_size=20)

    assert caleb.status_code == 200
    assert {item["candidate_id"] for item in caleb.json()["items"]} == {"C-1001"}
    assert all(item["region_code"] in {"US-MW", "US-NE"} for item in caleb.json()["items"])
    assert "C-1008" not in {item["candidate_id"] for item in caleb.json()["items"]}

    assert marisol.status_code == 200
    assert {item["candidate_id"] for item in marisol.json()["items"]} == {"C-1008"}


def test_admin_can_access_all_regions(client: TestClient, db_session: Session) -> None:
    """An admin with assigned_regions='*' can retrieve candidates from every region."""
    _seed_recruiters(db_session)
    imported = _upload(
        client,
        _csv(
            "C-1001,Alicia,Trent,alicia.trent@example.com,555-0100,US-MW,"
            "Full-Stack Engineer,95000,2026-05-14,Active,LinkedIn,ok",
            "C-1008,Nguyễn,Thị Hoa,hoa.nguyen@example.com,555-0108,PH-MNL,"
            "Frontend Engineer,48000,2026-05-25,Interviewing,Referral,unicode",
            "C-1009,Peter,Vance,p.vance@example.com,555-0109,US-W,"
            "Full-Stack Engineer,120000,2026-05-26,Active,LinkedIn,ok",
        ),
    )
    assert imported.json()["imported"] == 3

    response = _list(client, "R-101", page=1, page_size=20)

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 3
    assert {item["candidate_id"] for item in payload["items"]} == {
        "C-1001",
        "C-1008",
        "C-1009",
    }
    assert {item["region_code"] for item in payload["items"]} == {"US-MW", "PH-MNL", "US-W"}


def test_search_status_and_pagination_use_the_scoped_query(
    client: TestClient,
    db_session: Session,
) -> None:
    """Search, status, and pagination operate on the recruiter-scoped result set."""
    _seed_recruiters(db_session)
    imported = _upload(
        client,
        _csv(
            "C-1001,Alicia,Trent,alicia.trent@example.com,555-0100,US-MW,"
            "Full-Stack Engineer,95000,2026-05-14,Active,LinkedIn,ok",
            "C-1003,Priya,Raman,priya.raman@example.com,555-0103,US-MW,"
            "Data Engineer,102000,2026-05-18,Interviewing,Indeed,ok",
            "C-1016,Amara,Diallo,amara.diallo@example.com,555-0116,US-NE,"
            "Full-Stack Engineer,108000,2026-06-04,Active,Referral,ok",
            "C-1008,Nguyễn,Thị Hoa,hoa.nguyen@example.com,555-0108,PH-MNL,"
            "Frontend Engineer,48000,2026-05-25,Interviewing,Referral,unicode",
        ),
    )
    assert imported.json()["imported"] == 4

    search = _list(client, "R-102", search="Alicia", page=1, page_size=20)
    status = _list(client, "R-102", status="Interviewing", page=1, page_size=20)
    page_one = _list(client, "R-102", page=1, page_size=2)
    page_two = _list(client, "R-102", page=2, page_size=2)
    hidden_search = _list(client, "R-102", search="Nguyễn", page=1, page_size=20)

    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["candidate_id"] == "C-1001"

    assert status.status_code == 200
    assert status.json()["total"] == 1
    assert status.json()["items"][0]["candidate_id"] == "C-1003"
    assert status.json()["items"][0]["status"] == "Interviewing"

    assert page_one.status_code == 200
    assert page_one.json()["total"] == 3
    assert page_one.json()["page"] == 1
    assert page_one.json()["page_size"] == 2
    assert [item["candidate_id"] for item in page_one.json()["items"]] == [
        "C-1001",
        "C-1003",
    ]

    assert page_two.status_code == 200
    assert page_two.json()["total"] == 3
    assert page_two.json()["page"] == 2
    assert [item["candidate_id"] for item in page_two.json()["items"]] == ["C-1016"]

    assert hidden_search.status_code == 200
    assert hidden_search.json()["total"] == 0
    assert hidden_search.json()["items"] == []


def test_import_transaction_rolls_back_when_persistence_fails(
    client: TestClient,
    db_session: Session,
) -> None:
    """A real PostgreSQL write failure rolls back the entire import transaction."""
    response = _upload(
        client,
        _csv(
            "C-3001,Valid,One,valid.one@example.com,555-0301,US-MW,"
            "Full-Stack Engineer,95000,2026-05-14,Active,LinkedIn,ok",
            "C-3002,Valid,Two,valid.two@example.com,555-0302,US-NE,"
            "Backend Engineer,105000,2026-05-15,Active,Referral,ok",
            "C-3003,Overflow,Salary,overflow.salary@example.com,555-0303,US-MW,"
            "QA Engineer,9999999999,2026-05-16,Active,Indeed,exceeds integer range",
        ),
    )

    assert response.status_code == 500
    assert _candidate_count(db_session) == 0
    assert db_session.scalar(text("SELECT to_regclass('public.candidates')")) == "candidates"
