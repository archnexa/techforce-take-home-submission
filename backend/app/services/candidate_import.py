"""Candidate CSV import orchestration.

Parsing, validation, deduplication, and persistence stay in separate modules.
This service only sequences them inside one database transaction.
"""

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.exceptions import CsvParseError
from app.repositories.candidates import (
    bulk_insert_candidates,
    bulk_update_candidates,
    find_by_ids_or_emails,
)
from app.schemas.candidate_import import ImportReport
from app.services.csv_parser import parse_candidates_csv
from app.services.deduplication import deduplicate_candidates
from app.services.validation import validate_parsed_rows


def import_candidates_csv(session: Session, content: bytes) -> ImportReport:
    """Import a candidate CSV and return row-level results.

    The write set is committed in a single transaction. Any persistence failure
    rolls the transaction back so partial imports are not left behind.
    """
    try:
        text = _decode_csv(content)
        parsed_rows = parse_candidates_csv(text)
        valid_rows, rejected = validate_parsed_rows(parsed_rows)

        candidate_ids = [candidate.candidate_id for _, candidate in valid_rows]
        emails = [str(candidate.email) for _, candidate in valid_rows]
        existing = find_by_ids_or_emails(session, candidate_ids, emails)
        deduped = deduplicate_candidates(valid_rows, existing)

        imported = len(deduped.to_insert)
        merged = deduped.merged
        if imported + merged + len(deduped.rejected) != len(valid_rows):
            raise RuntimeError(
                "Import outcome accounting failed: every valid row must be "
                "imported, merged, or rejected"
            )

        # Updates run first so a candidate_id released by an email-merge winner
        # can be reused by a later insert without violating uniqueness.
        bulk_update_candidates(session, deduped.to_update)
        bulk_insert_candidates(session, deduped.to_insert)
        session.commit()
    except CsvParseError:
        session.rollback()
        raise
    except (SQLAlchemyError, UnicodeDecodeError):
        session.rollback()
        raise
    except Exception:
        session.rollback()
        raise

    rejected.extend(deduped.rejected)
    rejected.sort(key=lambda item: item.row)
    return ImportReport(
        imported=imported,
        merged=merged,
        rejected=rejected,
    )


def _decode_csv(content: bytes) -> str:
    """Decode uploaded CSV bytes as UTF-8 without interpreting cell values."""
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CsvParseError("CSV must be UTF-8 encoded") from exc
