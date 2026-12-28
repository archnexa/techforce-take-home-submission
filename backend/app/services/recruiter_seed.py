"""Seed the recruiter roster from recruiters.csv."""

import csv
import logging
from pathlib import Path

from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.models.recruiter import Recruiter, RecruiterRegion
from app.repositories.recruiters import count_recruiters

logger = logging.getLogger(__name__)


def seed_recruiters_if_empty(session: Session, csv_path: str) -> None:
    """Insert the recruiter roster when the recruiters table is empty."""
    if count_recruiters(session) > 0:
        return

    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(f"Recruiter roster not found: {path}")

    recruiter_rows, region_rows = _parse_recruiter_csv(path)
    if recruiter_rows:
        session.execute(insert(Recruiter), recruiter_rows)
    if region_rows:
        session.execute(insert(RecruiterRegion), region_rows)
    session.commit()
    logger.info("Seeded %s recruiters from %s", len(recruiter_rows), path)


def _parse_recruiter_csv(
    path: Path,
) -> tuple[list[dict[str, object]], list[dict[str, str]]]:
    """Parse recruiters.csv as inert strings and normalize region assignments."""
    recruiter_rows: list[dict[str, object]] = []
    region_rows: list[dict[str, str]] = []

    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for raw in reader:
            recruiter_id = (raw.get("recruiter_id") or "").strip()
            assigned = (raw.get("assigned_regions") or "").strip()
            is_global = assigned == "*"
            recruiter_rows.append(
                {
                    "recruiter_id": recruiter_id,
                    "full_name": (raw.get("full_name") or "").strip(),
                    "email": (raw.get("email") or "").strip().lower(),
                    "role": (raw.get("role") or "").strip(),
                    "is_global": is_global,
                }
            )
            if is_global:
                continue
            for region_code in assigned.split("|"):
                normalized = region_code.strip().upper()
                if normalized:
                    region_rows.append(
                        {
                            "recruiter_id": recruiter_id,
                            "region_code": normalized,
                        }
                    )

    return recruiter_rows, region_rows
