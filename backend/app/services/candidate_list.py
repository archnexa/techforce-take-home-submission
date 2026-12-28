"""Scoped candidate listing service."""

from sqlalchemy.orm import Session

from app.exceptions import RecruiterAccessError
from app.repositories.candidates import (
    CandidateListFilters,
    list_candidates_for_scope,
    scope_from_recruiter,
)
from app.repositories.recruiters import get_recruiter_by_id
from app.schemas.candidate import CandidateListResponse, CandidateRead


def list_candidates(
    session: Session,
    recruiter_id: str | None,
    search: str | None,
    status: str | None,
    page: int,
    page_size: int,
) -> CandidateListResponse:
    """Resolve the recruiter and return a SQL-scoped candidate page."""
    if recruiter_id is None or recruiter_id.strip() == "":
        raise RecruiterAccessError("Unknown recruiter")

    recruiter = get_recruiter_by_id(session, recruiter_id.strip())
    if recruiter is None:
        raise RecruiterAccessError("Unknown recruiter")

    items, total = list_candidates_for_scope(
        session,
        scope_from_recruiter(recruiter),
        CandidateListFilters(
            search=search.strip() if search else None,
            status=status,
            page=page,
            page_size=page_size,
        ),
    )
    return CandidateListResponse(
        items=[CandidateRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )
