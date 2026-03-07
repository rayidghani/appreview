from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen


DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/appreview")
JOTFORM_API_BASE = os.getenv("JOTFORM_API_BASE", "https://api.jotform.com")


@dataclass
class ImportStats:
    applications_upserted: int = 0
    reviews_upserted: int = 0
    reviewers_upserted: int = 0
    skipped_applications: int = 0
    skipped_reviews: int = 0


def _normalize_key(raw: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "_" for ch in raw).strip("_")


def _parse_time(raw: str | None) -> datetime:
    if not raw:
        return datetime.now(timezone.utc)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%dT%H:%M:%S%z"):
        try:
            dt = datetime.strptime(raw, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return datetime.now(timezone.utc)


def _flatten_answers(submission: dict[str, Any]) -> dict[str, str]:
    answers = submission.get("answers", {})
    flattened: dict[str, str] = {}
    for answer in answers.values():
        if not isinstance(answer, dict):
            continue
        keys = [answer.get("name"), answer.get("text")]
        value = answer.get("answer")
        if isinstance(value, list):
            value = ", ".join(str(v) for v in value)
        if value is None:
            continue
        for key in keys:
            if key:
                flattened[_normalize_key(str(key))] = str(value)
    return flattened


def fetch_submissions(api_key: str, form_id: str) -> list[dict[str, Any]]:
    params = urlencode({"apiKey": api_key, "limit": 1000})
    url = f"{JOTFORM_API_BASE}/form/{form_id}/submissions?{params}"
    with urlopen(url) as response:  # nosec - Jotform API endpoint is configured by env
        payload = json.loads(response.read().decode("utf-8"))
    return payload.get("content", [])


def import_applications(conn: Any, submissions: list[dict[str, Any]]) -> ImportStats:
    stats = ImportStats()
    app_id_field = _normalize_key(os.getenv("APPLICATION_ID_FIELD", "application_id"))
    app_name_field = _normalize_key(os.getenv("APPLICANT_NAME_FIELD", "applicant_name"))
    eval_url_field = _normalize_key(os.getenv("EVAL_FORM_URL_FIELD", "eval_form_url"))
    cv_field = _normalize_key(os.getenv("CV_URL_FIELD", "cv_url"))
    transcript_field = _normalize_key(os.getenv("TRANSCRIPT_URL_FIELD", "transcript_url"))
    rec_field = _normalize_key(os.getenv("RECOMMENDATION_URL_FIELD", "recommendation_bundle_url"))

    with conn.cursor() as cur:
        for submission in submissions:
            row = _flatten_answers(submission)
            application_id = row.get(app_id_field)
            applicant_name = row.get(app_name_field, "Unknown Applicant")
            eval_form_url = row.get(eval_url_field)
            if not application_id or not eval_form_url:
                stats.skipped_applications += 1
                continue
            cur.execute(
                """
                insert into applications (id, applicant_name, eval_form_url, cv_url, transcript_url, recommendation_bundle_url, submitted_at)
                values (%s, %s, %s, %s, %s, %s, %s)
                on conflict (id) do update set
                  applicant_name = excluded.applicant_name,
                  eval_form_url = excluded.eval_form_url,
                  cv_url = excluded.cv_url,
                  transcript_url = excluded.transcript_url,
                  recommendation_bundle_url = excluded.recommendation_bundle_url
                """,
                (
                    application_id,
                    applicant_name,
                    eval_form_url,
                    row.get(cv_field),
                    row.get(transcript_field),
                    row.get(rec_field),
                    _parse_time(submission.get("created_at")),
                ),
            )
            stats.applications_upserted += 1
    return stats


def import_reviews(conn: Any, submissions: list[dict[str, Any]]) -> ImportStats:
    stats = ImportStats()
    app_id_field = _normalize_key(os.getenv("APPLICATION_ID_FIELD", "application_id"))
    reviewer_field = _normalize_key(os.getenv("REVIEWER_ID_FIELD", "reviewer_id"))

    with conn.cursor() as cur:
        for submission in submissions:
            row = _flatten_answers(submission)
            application_id = row.get(app_id_field)
            reviewer_id = row.get(reviewer_field)
            submission_id = str(submission.get("id", ""))
            if not application_id or not reviewer_id or not submission_id:
                stats.skipped_reviews += 1
                continue

            email = reviewer_id if "@" in reviewer_id else f"{reviewer_id}@example.local"
            cur.execute(
                """
                insert into reviewers (id, email, display_name)
                values (%s, %s, %s)
                on conflict (id) do update set display_name = excluded.display_name
                """,
                (reviewer_id, email, reviewer_id),
            )
            stats.reviewers_upserted += 1

            cur.execute(
                """
                insert into reviews (reviewer_id, application_id, jotform_submission_id, submitted, submitted_at)
                values (%s, %s, %s, true, %s)
                on conflict (reviewer_id, application_id) do update set
                  jotform_submission_id = excluded.jotform_submission_id,
                  submitted = true,
                  submitted_at = excluded.submitted_at
                """,
                (reviewer_id, application_id, submission_id, _parse_time(submission.get("updated_at") or submission.get("created_at"))),
            )
            stats.reviews_upserted += 1
    return stats


def main() -> None:
    api_key = os.getenv("JOTFORM_API_KEY")
    app_form_id = os.getenv("JOTFORM_APPLICATION_FORM_ID")
    review_form_id = os.getenv("JOTFORM_REVIEW_FORM_ID")
    if not api_key or not app_form_id:
        raise SystemExit("JOTFORM_API_KEY and JOTFORM_APPLICATION_FORM_ID are required")

    import psycopg

    with psycopg.connect(DATABASE_URL) as conn:
        app_submissions = fetch_submissions(api_key, app_form_id)
        app_stats = import_applications(conn, app_submissions)

        review_stats = ImportStats()
        if review_form_id:
            review_submissions = fetch_submissions(api_key, review_form_id)
            review_stats = import_reviews(conn, review_submissions)

        conn.commit()

    print(
        "Import complete:",
        {
            "applications_upserted": app_stats.applications_upserted,
            "reviews_upserted": review_stats.reviews_upserted,
            "reviewers_upserted": review_stats.reviewers_upserted,
            "skipped_applications": app_stats.skipped_applications,
            "skipped_reviews": review_stats.skipped_reviews,
        },
    )


if __name__ == "__main__":
    main()
