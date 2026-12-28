"""Deterministic candidate deduplication and conflict handling."""

from dataclasses import dataclass
from datetime import date

from app.models.candidate import Candidate
from app.schemas.candidate_import import CandidateImportRow, ImportRejection

PERSISTED_FIELDS: tuple[str, ...] = (
    "candidate_id",
    "first_name",
    "last_name",
    "email",
    "phone",
    "region_code",
    "desired_role",
    "salary_expectation",
    "applied_date",
    "status",
    "source",
    "notes",
)


@dataclass
class CandidateRecord:
    """A normalized candidate plus its source CSV line, if it came from the file."""

    candidate: CandidateImportRow
    row_number: int | None
    existing_id: int | None = None


@dataclass
class DedupResult:
    """Deduplication outcome ready for persistence."""

    to_insert: list[CandidateImportRow]
    to_update: list[tuple[int, CandidateImportRow]]
    merged: int
    rejected: list[ImportRejection]


def candidate_from_orm(model: Candidate) -> CandidateImportRow:
    """Convert a persisted candidate into the import schema for comparisons."""
    return CandidateImportRow(
        candidate_id=model.candidate_id,
        first_name=model.first_name,
        last_name=model.last_name,
        email=model.email,
        phone=model.phone,
        region_code=model.region_code,
        desired_role=model.desired_role,
        salary_expectation=model.salary_expectation,
        applied_date=model.applied_date,
        status=model.status,
        source=model.source,
        notes=model.notes,
    )


def records_equal(left: CandidateImportRow, right: CandidateImportRow) -> bool:
    """Return True when two normalized candidates have identical persisted fields."""
    return all(
        _field_value(left, field) == _field_value(right, field)
        for field in PERSISTED_FIELDS
    )


def deduplicate_candidates(
    valid_rows: list[tuple[int, CandidateImportRow]],
    existing: list[Candidate],
) -> DedupResult:
    """Apply documented merge and collision rules in file order.

    Rules:
    - Exact duplicates are merged.
    - Same email records keep one winner: earlier applied_date, then earlier
      source. Existing database rows win date ties against later file rows.
    - Same candidate_id with a different email is a collision and is rejected.
    - Live identity indexes are updated when a winner changes candidate_id, so a
      later valid row can reuse a released ID.
    """
    winners_by_id: dict[str, CandidateRecord] = {}
    winners_by_email: dict[str, CandidateRecord] = {}
    rejected: list[ImportRejection] = []
    merged = 0
    originals_by_pk = {model.id: model for model in existing}

    for model in existing:
        record = CandidateRecord(
            candidate=candidate_from_orm(model),
            row_number=None,
            existing_id=model.id,
        )
        winners_by_id[record.candidate.candidate_id] = record
        winners_by_email[str(record.candidate.email)] = record

    for row_number, candidate in valid_rows:
        incoming = CandidateRecord(candidate=candidate, row_number=row_number)
        incumbent_by_id = winners_by_id.get(candidate.candidate_id)
        incumbent_by_email = winners_by_email.get(str(candidate.email))

        if incumbent_by_id is not None and str(incumbent_by_id.candidate.email) != str(
            candidate.email
        ):
            rejected.append(
                ImportRejection(
                    row=row_number,
                    reason=_collision_reason(incumbent_by_id),
                )
            )
            continue

        incumbent = incumbent_by_id or incumbent_by_email
        if incumbent is None:
            winners_by_id[candidate.candidate_id] = incoming
            winners_by_email[str(candidate.email)] = incoming
            continue

        merged += 1
        if records_equal(incumbent.candidate, candidate):
            continue

        if _incoming_wins(incoming, incumbent):
            _replace_winner(winners_by_id, winners_by_email, incumbent, incoming)

    to_insert: list[CandidateImportRow] = []
    to_update: list[tuple[int, CandidateImportRow]] = []
    seen_emails: set[str] = set()

    for record in winners_by_id.values():
        email = str(record.candidate.email)
        if email in seen_emails:
            continue
        seen_emails.add(email)

        if record.existing_id is None:
            to_insert.append(record.candidate)
            continue

        original = originals_by_pk[record.existing_id]
        if not records_equal(candidate_from_orm(original), record.candidate):
            to_update.append((record.existing_id, record.candidate))

    return DedupResult(
        to_insert=to_insert,
        to_update=to_update,
        merged=merged,
        rejected=rejected,
    )


def _incoming_wins(incoming: CandidateRecord, incumbent: CandidateRecord) -> bool:
    """Return True when the incoming record should replace the incumbent."""
    if incoming.candidate.applied_date < incumbent.candidate.applied_date:
        return True
    if incoming.candidate.applied_date > incumbent.candidate.applied_date:
        return False
    if incumbent.row_number is None:
        return False
    if incoming.row_number is None:
        return True
    return incoming.row_number < incumbent.row_number


def _replace_winner(
    winners_by_id: dict[str, CandidateRecord],
    winners_by_email: dict[str, CandidateRecord],
    incumbent: CandidateRecord,
    incoming: CandidateRecord,
) -> None:
    """Replace an incumbent winner and release any candidate_id it no longer holds."""
    winners_by_id.pop(incumbent.candidate.candidate_id, None)
    winners_by_email.pop(str(incumbent.candidate.email), None)
    replacement = CandidateRecord(
        candidate=incoming.candidate,
        row_number=incoming.row_number,
        existing_id=incumbent.existing_id,
    )
    winners_by_id[replacement.candidate.candidate_id] = replacement
    winners_by_email[str(replacement.candidate.email)] = replacement


def _collision_reason(incumbent: CandidateRecord) -> str:
    """Build a specific candidate_id collision reason."""
    if incumbent.row_number is None:
        return (
            "candidate_id collision with existing candidate "
            f"{incumbent.candidate.candidate_id}"
        )
    return f"candidate_id collision with row {incumbent.row_number}"


def _field_value(candidate: CandidateImportRow, field: str) -> object:
    """Return a comparable field value, unwrapping enums."""
    value = getattr(candidate, field)
    if hasattr(value, "value"):
        return value.value
    if field == "email":
        return str(value)
    if isinstance(value, date):
        return value
    return value
