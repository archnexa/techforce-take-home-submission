# Import policies

## Normalization

- Emails are trimmed and lowercased. `[at]` is not rewritten to `@`.
- Region codes are trimmed and uppercased. Only `US-MW`, `US-NE`, `US-SE`, `US-W`, `PH-MNL`, and `CO-BOG` are accepted. Values such as `USW` are rejected.
- Status matching is case-insensitive against `Active`, `Screening`, `Interviewing`, and `Withdrawn`. Misspellings such as `actve` and unknown values such as `on hold` are rejected.
- Accepted dates: `YYYY-MM-DD`, `MM/DD/YYYY`, and `DD-Mon-YYYY` with English month abbreviations. Empty and impossible dates are rejected.
- Salary: empty or `negotiable` becomes null; `$` and thousands commas are stripped; remaining digits become an integer. Other values, including `85k`, are rejected.
- Names and notes keep Unicode. Optional empty phone and notes become null.
- SQL-looking text is stored as literal data.

## Dedup and conflicts

- `row` in the import report is the 1-based physical CSV line where the record starts. The header is line 1.
- Exact duplicates after normalization are merged.
- Same normalized email keeps one winner: earlier `applied_date`, then the earlier source. Existing database rows win date ties against later file rows. Losers are counted as `merged`. Fields are not blended.
- Same `candidate_id` with a different email is a collision. The first accepted record is kept and the later row is rejected.
- Invalid rows are rejected with a specific reason and never silently dropped.
- Every valid row is imported, merged, or rejected. `imported + merged + len(rejected)` equals the number of CSV data rows.
- An email-merge winner may rewrite `candidate_id` on the kept database row. The previous ID is released for later valid rows in the same file.
- Identity-changing updates are persisted before inserts so uniqueness constraints stay intact.

## Authorization

- `GET /api/v1/candidates` identifies the caller with `X-Recruiter-Id`.
- The recruiter is loaded from PostgreSQL. Unknown or missing IDs return HTTP 403.
- Admins with `assigned_regions='*'` are stored as global and see every region.
- Other recruiters are restricted with `candidates.region_code IN (...)` in the SQLAlchemy query.
- Search, status, pagination, and total count use that same scoped query.
- Candidate reads go through the scoped repository. Import writes do not return candidate records.
- `POST /api/v1/candidates/import` requires `X-Import-Admin-Credential` matching `IMPORT_ADMIN_CREDENTIAL`. Missing or invalid credentials return HTTP 401 and do not modify data.

## Persistence

- Import validation happens before writes.
- Accepted inserts and updates are batched.
- Updates are applied before inserts.
- The write set commits in one transaction and rolls back on persistence failure.
