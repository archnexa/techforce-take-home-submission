"""Row-level Pydantic validation for parsed CSV records."""

from pydantic import ValidationError

from app.schemas.candidate_import import CandidateImportRow, ImportRejection
from app.services.csv_parser import EXPECTED_HEADERS, ParsedCsvRow


def validate_parsed_rows(
    rows: list[ParsedCsvRow],
) -> tuple[list[tuple[int, CandidateImportRow]], list[ImportRejection]]:
    """Validate parsed rows and keep original CSV line numbers on every result."""
    accepted: list[tuple[int, CandidateImportRow]] = []
    rejected: list[ImportRejection] = []

    for row in rows:
        if row.column_count != len(EXPECTED_HEADERS):
            rejected.append(
                ImportRejection(
                    row=row.row_number,
                    reason=(
                        f"row has {row.column_count} columns; "
                        f"expected {len(EXPECTED_HEADERS)}"
                    ),
                )
            )
            continue

        try:
            candidate = CandidateImportRow.model_validate(row.values)
        except ValidationError as exc:
            rejected.append(
                ImportRejection(row=row.row_number, reason=format_validation_error(exc))
            )
            continue

        accepted.append((row.row_number, candidate))

    return accepted, rejected


def format_validation_error(exc: ValidationError) -> str:
    """Convert a Pydantic error into a stable, specific rejection reason."""
    reasons: list[str] = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error["loc"]) or "row"
        message = str(error["msg"])
        if message.startswith("Value error, "):
            message = message.removeprefix("Value error, ")
        if error["type"] == "missing":
            message = f"{location} is missing"
        elif error["type"] in {"string_too_short", "too_short"}:
            message = f"{location} is missing"
        elif "email" in location and error["type"] != "value_error":
            message = "email is invalid"
        reasons.append(message if location in message else f"{location}: {message}")
    return "; ".join(reasons)
