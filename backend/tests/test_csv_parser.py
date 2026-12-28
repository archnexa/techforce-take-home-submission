"""Unit tests for CSV parsing and physical line numbers."""

from app.services.csv_parser import parse_candidates_csv


def test_parser_preserves_physical_line_numbers_for_multiline_records() -> None:
    """A quoted multiline record keeps the line where the record starts."""
    content = (
        "candidate_id,first_name,last_name,email,phone,region_code,desired_role,"
        "salary_expectation,applied_date,status,source,notes\n"
        "C-1001,Alicia,Trent,alicia.trent@example.com,555,US-MW,Engineer,90000,"
        "2026-05-14,Active,LinkedIn,ok\n"
        'C-1050,Oliver,Grant,oliver.grant@example.com,555,US-NE,Engineer,90000,'
        '2026-07-13,Active,LinkedIn,"Interview notes:\n'
        "Round 1 passed.\n"
        'Round 2 pending."\n'
        "C-1051,Ivan,Petrov,ivan.petrov@example.com,555,US-MW,Engineer,90000,"
        "2026-07-15,Active,LinkedIn,ok\n"
    )

    rows = parse_candidates_csv(content)

    assert [row.row_number for row in rows] == [2, 3, 6]
    assert rows[1].values["candidate_id"] == "C-1050"
    assert "Round 1 passed." in rows[1].values["notes"]
    assert rows[2].values["candidate_id"] == "C-1051"
