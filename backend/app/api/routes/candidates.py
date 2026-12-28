"""Candidate import and scoped list routes."""

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_db, require_import_admin
from app.config import Settings
from app.exceptions import CsvParseError, RecruiterAccessError, UploadValidationError
from app.models.enums import CandidateStatus
from app.schemas.candidate import CandidateListResponse
from app.schemas.candidate_import import ImportReport
from app.services.candidate_import import import_candidates_csv
from app.services.candidate_list import list_candidates
from app.services.csv_upload import read_validated_csv_upload

router = APIRouter(prefix="/api/v1/candidates", tags=["candidates"])


@router.get("", response_model=CandidateListResponse)
def get_candidates(
    search: str | None = Query(default=None),
    status_filter: CandidateStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    x_recruiter_id: str | None = Header(default=None, alias="X-Recruiter-Id"),
    session: Session = Depends(get_db),
) -> CandidateListResponse:
    """Return a paginated candidate list scoped to the calling recruiter."""
    try:
        return list_candidates(
            session=session,
            recruiter_id=x_recruiter_id,
            search=search,
            status=status_filter.value if status_filter else None,
            page=page,
            page_size=page_size,
        )
    except RecruiterAccessError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


@router.post("/import", response_model=ImportReport, status_code=status.HTTP_200_OK)
async def import_candidates(
    file: UploadFile = File(...),
    session: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    _: None = Depends(require_import_admin),
) -> ImportReport:
    """Accept a multipart CSV upload and return the import report."""
    try:
        content = await read_validated_csv_upload(file, settings.max_upload_bytes)
        return import_candidates_csv(session, content)
    except UploadValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except CsvParseError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Candidate import failed",
        ) from exc
