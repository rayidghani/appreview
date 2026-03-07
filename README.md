# Application Review Router (DSSG Fellowship)

This repository provides a runnable MVP for routing reviewers to the **next Jotform evaluation link** while ensuring each application gets at least **2 completed reviews**.

## What this does

- Reviewers authenticate in your app (plug in your auth provider).
- The API picks the next eligible application for that reviewer.
- The API returns the application id + evaluation form URL.
- Prioritization ensures low-review applications are routed first.

## Project files

- `backend/service.py`: FastAPI app with `/reviews/next` and `/healthz` endpoints.
- `backend/allocator.py`: in-memory allocator logic equivalent to SQL policy.
- `sql/schema.sql`: PostgreSQL schema for applications/reviewers/reviews/assignments.
- `sql/next_assignment.sql`: reference selection query.
- `docker-compose.yml`: local API + Postgres setup.
- `Dockerfile`: container image for deployment.
- `tests/test_allocator.py`: allocator tests.

## 1) Run locally (without Docker)

### Prereqs

- Python 3.11+
- PostgreSQL 14+

### Steps

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a DB and apply schema:

```bash
createdb appreview
psql -d appreview -f sql/schema.sql
```

Set env var and start API:

```bash
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/appreview
uvicorn backend.service:app --reload --host 0.0.0.0 --port 8000
```

Health check:

```bash
curl http://localhost:8000/healthz
```

Request next review for reviewer `rev_1`:

```bash
curl -X POST 'http://localhost:8000/reviews/next?reviewer_id=rev_1'
```

## 2) Run locally with Docker Compose

```bash
docker compose up --build -d
```

Initialize schema:

```bash
docker compose exec -T db psql -U postgres -d appreview -f /app/sql/schema.sql
```

> If your container does not mount repo files into `db`, run schema from host:

```bash
cat sql/schema.sql | docker compose exec -T db psql -U postgres -d appreview
```

Check API:

```bash
curl http://localhost:8000/healthz
```

## 3) Minimal deployment plan

### Recommended stack

- **API**: Deploy Docker image on Render, Railway, Fly.io, ECS, or Cloud Run.
- **Database**: Managed Postgres (Render Postgres, RDS, Neon, Supabase, etc.).
- **Auth**: Clerk/Auth0/Supabase Auth/Google OAuth.

### Deployment steps

1. Provision managed Postgres.
2. Run `sql/schema.sql` once as a migration.
3. Set `DATABASE_URL` in your deployment environment.
4. Deploy container from this repo.
5. Expose `POST /reviews/next` behind reviewer authentication.
6. Connect your Jotform review submission sync/webhook to write `reviews.submitted=true`.

## 4) How reviewer assignment works

Priority order:

1. Exclude applications already reviewed by this reviewer.
2. Prioritize applications with `< 2` submitted reviews.
3. Then choose fewest submitted reviews.
4. Tie-break by oldest assignment time (or oldest submitted application).

## 5) Production hardening checklist

- Put `/reviews/next` behind auth and rate limiting.
- Add idempotency key per button click if needed.
- Log assignment events for auditability.
- Add dashboard: coverage by application + reviewer load.
- Keep CV/transcript links signed and time-limited.


## 6) Import data from Jotform

Yes — this repo now includes `backend/jotform_import.py` to ingest Jotform submissions into Postgres.

Set env vars:

```bash
export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/appreview
export JOTFORM_API_KEY=your_jotform_api_key
export JOTFORM_APPLICATION_FORM_ID=your_application_form_id
# optional if you also want to import submitted reviews
export JOTFORM_REVIEW_FORM_ID=your_review_form_id
```

Run importer:

```bash
python -m backend.jotform_import
```

Optional field mapping overrides (if your Jotform question names differ):

- `APPLICATION_ID_FIELD` (default: `application_id`)
- `APPLICANT_NAME_FIELD` (default: `applicant_name`)
- `EVAL_FORM_URL_FIELD` (default: `eval_form_url`)
- `CV_URL_FIELD` (default: `cv_url`)
- `TRANSCRIPT_URL_FIELD` (default: `transcript_url`)
- `RECOMMENDATION_URL_FIELD` (default: `recommendation_bundle_url`)
- `REVIEWER_ID_FIELD` (default: `reviewer_id`)
