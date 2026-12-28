"""Safe CSV parsing for candidate imports.

The parser uses the stdlib csv module only. Cell values are treated as inert
strings and are never executed or interpolated into SQL.
"""

import csv
import io
from dataclasses import dataclass

from app.exceptions import CsvParseError

EXPECTED_HEADERS: tuple[str, ...] = (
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


@dataclass(frozen=True)
class ParsedCsvRow:
    """One CSV record with the physical line number where the record starts."""

    row_number: int
    values: dict[str, str]
    column_count: int


def parse_candidates_csv(content: str) -> list[ParsedCsvRow]:
    """Parse candidate CSV text into rows that preserve original start lines.

    ``row_number`` is the 1-based physical line in the uploaded file. The header
    is line 1. Multiline quoted records keep the line where the record begins.
    """
    if content.startswith("\ufeff"):
        content = content.lstrip("\ufeff")

    stream = io.StringIO(content)
    reader = csv.reader(stream)

    try:
        raw_header = next(reader)
    except StopIteration as exc:
        raise CsvParseError("CSV is empty") from exc
    except csv.Error as exc:
        raise CsvParseError("CSV is malformed") from exc

    header = [column.strip() for column in raw_header]
    if tuple(header) != EXPECTED_HEADERS:
        raise CsvParseError(
            "CSV header must be: " + ",".join(EXPECTED_HEADERS)
        )

    rows: list[ParsedCsvRow] = []
    previous_line = reader.line_num

    try:
        for raw_record in reader:
            start_line = previous_line + 1
            previous_line = reader.line_num
            values = {
                header[index]: raw_record[index] if index < len(raw_record) else ""
                for index in range(len(header))
            }
            rows.append(
                ParsedCsvRow(
                    row_number=start_line,
                    values=values,
                    column_count=len(raw_record),
                )
            )
    except csv.Error as exc:
        raise CsvParseError("CSV is malformed") from exc

    return rows
