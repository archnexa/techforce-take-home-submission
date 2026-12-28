"""Create database tables from ORM metadata."""

import logging

from app.db.base import Base
from app.db.session import get_engine
from app.models import Candidate, Recruiter, RecruiterRegion

logger = logging.getLogger(__name__)


def init_db() -> None:
    """Create all registered tables if they do not already exist."""
    # Import side effects register models on Base.metadata.
    _ = (Candidate, Recruiter, RecruiterRegion)
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables are initialized")


def main() -> None:
    """CLI entry point: initialize engine from settings and create tables."""
    from app.config import get_settings
    from app.db.session import dispose_engine, init_engine

    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    init_engine(settings)
    try:
        init_db()
        from app.db.session import get_session_factory
        from app.services.recruiter_seed import seed_recruiters_if_empty

        session = get_session_factory()()
        try:
            seed_recruiters_if_empty(session, settings.recruiters_csv_path)
        finally:
            session.close()
    finally:
        dispose_engine()


if __name__ == "__main__":
    main()
