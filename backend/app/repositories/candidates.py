"""Candidate persistence and region-scoped reads."""

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import Select, false, func, insert, or_, select, update
from sqlalchemy.orm import Session

from app.models.candidate import Candidate
from app.models.recruiter import Recruiter
from app.schemas.candidate_import import CandidateImportRow


@dataclass(frozen=True)
class RecruiterScope:
    """Authorization scope applied to every candidate read query."""

    recruiter_id: str
    is_global: bool
    region_codes: tuple[str, ...]


@dataclass(frozen=True)
class CandidateListFilters:
    """Search, status, and pagination inputs for a scoped candidate list."""

    search: str | None
    status: str | None
    page: int
    page_size: int


def scope_from_recruiter(recruiter: Recruiter) -> RecruiterScope:
    """Build a query scope from a recruiter loaded with regions."""
    return RecruiterScope(
        recruiter_id=recruiter.recruiter_id,
        is_global=recruiter.is_global,
        region_codes=tuple(sorted(region.region_code for region in recruiter.regions)),
    )


def find_by_ids_or_emails(
    session: Session,
    candidate_ids: list[str],
    emails: list[str],
) -> list[Candidate]:
    """Load existing candidates that could collide with an import batch."""
    if not candidate_ids and not emails:
        return []

    conditions = []
    if candidate_ids:
        conditions.append(Candidate.candidate_id.in_(candidate_ids))
    if emails:
        conditions.append(Candidate.email.in_(emails))

    statement = select(Candidate).where(or_(*conditions))
    return list(session.scalars(statement).all())


def bulk_insert_candidates(session: Session, rows: list[CandidateImportRow]) -> None:
    """Insert accepted candidates in one batched statement."""
    if not rows:
        return
    session.execute(insert(Candidate), [_row_to_mapping(row) for row in rows])
    session.flush()


def bulk_update_candidates(
    session: Session,
    rows: list[tuple[int, CandidateImportRow]],
) -> None:
    """Update existing candidates in one batched statement."""
    if not rows:
        return

    now = datetime.now(timezone.utc)
    payloads = []
    for candidate_pk, row in rows:
        mapping = _row_to_mapping(row)
        mapping["id"] = candidate_pk
        mapping["updated_at"] = now
        payloads.append(mapping)
    session.execute(update(Candidate), payloads)
    session.flush()


def list_candidates_for_scope(
    session: Session,
    scope: RecruiterScope,
    filters: CandidateListFilters,
) -> tuple[list[Candidate], int]:
    """Return one page of candidates and the scoped total count.

    Region restrictions, search, status, and pagination are applied in SQL.
    """
    base = _scoped_candidate_select(scope, filters)
    total = int(
        session.scalar(select(func.count()).select_from(base.subquery())) or 0
    )
    offset = (filters.page - 1) * filters.page_size
    page_statement = (
        base.order_by(Candidate.candidate_id).offset(offset).limit(filters.page_size)
    )
    items = list(session.scalars(page_statement).all())
    return items, total


def get_candidate_for_scope(
    session: Session,
    scope: RecruiterScope,
    candidate_id: str,
) -> Candidate | None:
    """Load one candidate only if it is visible inside the recruiter scope."""
    statement = _apply_region_scope(select(Candidate), scope).where(
        Candidate.candidate_id == candidate_id
    )
    return session.scalars(statement).first()


def _scoped_candidate_select(
    scope: RecruiterScope,
    filters: CandidateListFilters,
) -> Select[tuple[Candidate]]:
    """Build the shared scoped SELECT used by list and count queries."""
    statement = _apply_region_scope(select(Candidate), scope)
    if filters.status:
        statement = statement.where(Candidate.status == filters.status)
    if filters.search:
        pattern = f"%{_escape_like(filters.search)}%"
        statement = statement.where(
            or_(
                Candidate.first_name.ilike(pattern, escape="\\"),
                Candidate.last_name.ilike(pattern, escape="\\"),
                Candidate.email.ilike(pattern, escape="\\"),
                Candidate.desired_role.ilike(pattern, escape="\\"),
            )
        )
    return statement


def _apply_region_scope(
    statement: Select[tuple[Candidate]],
    scope: RecruiterScope,
) -> Select[tuple[Candidate]]:
    """Restrict a candidate SELECT to the recruiter's assigned regions."""
    if scope.is_global:
        return statement
    if not scope.region_codes:
        return statement.where(false())
    return statement.where(Candidate.region_code.in_(scope.region_codes))


def _escape_like(value: str) -> str:
    """Escape LIKE wildcards so search text is treated literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _row_to_mapping(row: CandidateImportRow) -> dict[str, object]:
    """Convert a validated import row into a bound-parameter mapping."""
    return {
        "candidate_id": row.candidate_id,
        "first_name": row.first_name,
        "last_name": row.last_name,
        "email": str(row.email),
        "phone": row.phone,
        "region_code": row.region_code.value,
        "desired_role": row.desired_role,
        "salary_expectation": row.salary_expectation,
        "applied_date": row.applied_date,
        "status": row.status.value,
        "source": row.source,
        "notes": row.notes,
    }
