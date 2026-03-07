from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

import psycopg
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/appreview")

app = FastAPI(title="DSSG Review Router", version="0.1.0")


class NextReviewResponse(BaseModel):
    application_id: str
    eval_form_url: str


@contextmanager
def db() -> Iterator[psycopg.Connection]:
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("select 1")
        yield conn


@app.get("/healthz")
def healthcheck() -> dict[str, str]:
    with db():
        return {"status": "ok"}


@app.post("/reviews/next", response_model=NextReviewResponse)
def next_review(reviewer_id: str) -> NextReviewResponse:
    query = """
    with review_counts as (
      select
        a.id as application_id,
        coalesce(rc.submitted_reviews, 0) as submitted_reviews,
        ac.last_assigned_at
      from applications a
      left join (
        select application_id, count(*) as submitted_reviews
        from reviews
        where submitted = true
        group by application_id
      ) rc on rc.application_id = a.id
      left join (
        select application_id, max(assigned_at) as last_assigned_at
        from review_assignments
        group by application_id
      ) ac on ac.application_id = a.id
      where a.active = true
    ),
    eligible as (
      select
        a.id,
        a.eval_form_url,
        rc.submitted_reviews,
        rc.last_assigned_at,
        a.submitted_at
      from applications a
      join review_counts rc on rc.application_id = a.id
      where a.active = true
        and not exists (
          select 1
          from reviews r2
          where r2.application_id = a.id
            and r2.reviewer_id = %(reviewer_id)s
        )
    ),
    picked as (
      select id, eval_form_url
      from eligible
      order by
        case when submitted_reviews < 2 then 0 else 1 end,
        submitted_reviews asc,
        coalesce(last_assigned_at, submitted_at) asc,
        submitted_at asc
      limit 1
      for update skip locked
    )
    insert into review_assignments (reviewer_id, application_id)
    select %(reviewer_id)s, p.id
    from picked p
    on conflict (reviewer_id, application_id) do nothing
    returning application_id;
    """

    with db() as conn:
        with conn.cursor() as cur:
            cur.execute("begin")
            cur.execute(query, {"reviewer_id": reviewer_id})
            row = cur.fetchone()
            if not row:
                conn.commit()
                raise HTTPException(status_code=404, detail="No eligible applications remain")
            application_id = row[0]
            cur.execute(
                "select eval_form_url from applications where id = %s",
                (application_id,),
            )
            url_row = cur.fetchone()
            conn.commit()

    if not url_row:
        raise HTTPException(status_code=500, detail="Assigned application missing")

    return NextReviewResponse(application_id=application_id, eval_form_url=url_row[0])
