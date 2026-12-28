# TechForce Recruiting Platform

Backend foundation for candidate import and region-scoped recruiter views.

## Stack

- Python, FastAPI, Pydantic v2
- SQLAlchemy 2.x
- PostgreSQL
- pytest

CSV import and scoped recruiter listing are implemented.

Import policy is documented in `NOTES.md`.

## Setup

1. Copy environment defaults:

```bash
cp .env.example .env
```

2. Start PostgreSQL:

```bash
docker compose up -d
```

3. Create a virtualenv and install backend dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

4. Initialize tables:

```bash
cd backend
python -m app.db.init_db
```

5. Run the API:

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

6. Run the frontend:

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173).

Health check: [http://localhost:8000/health](http://localhost:8000/health)

Import a CSV:

```bash
curl -H "X-Import-Admin-Credential: $IMPORT_ADMIN_CREDENTIAL" \
  -F "file=@candidates_import.csv" \
  http://localhost:8000/api/v1/candidates/import
```

List candidates as a recruiter:

```bash
curl -H "X-Recruiter-Id: R-102" "http://localhost:8000/api/v1/candidates?page=1&page_size=20"
```


## Tests

```bash
cd backend
pytest
```

Integration tests use `TEST_DATABASE_URL` (`techforce_test`).

## Configuration

All runtime settings come from environment variables, optionally loaded from `.env`. See `.env.example`. The application refuses non-PostgreSQL database URLs.
