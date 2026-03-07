from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional


@dataclass(frozen=True)
class Application:
    id: str
    eval_form_url: str
    submitted_at: datetime
    active: bool = True


@dataclass(frozen=True)
class Review:
    application_id: str
    reviewer_id: str
    submitted: bool = True


@dataclass(frozen=True)
class Assignment:
    application_id: str
    reviewer_id: str
    assigned_at: datetime


@dataclass(frozen=True)
class NextAssignment:
    application_id: str
    eval_form_url: str



def choose_next_application(
    reviewer_id: str,
    applications: Iterable[Application],
    reviews: Iterable[Review],
    assignments: Iterable[Assignment],
    min_reviews: int = 2,
) -> Optional[NextAssignment]:
    """Pick the next application for a reviewer.

    Priority order:
    1) Only active applications reviewer has not already reviewed.
    2) Applications with fewer submitted reviews than `min_reviews` first.
    3) Then applications with fewer total submitted reviews.
    4) Tie-break by oldest assignment timestamp (or oldest submitted_at if never assigned).
    """

    apps = [app for app in applications if app.active]
    if not apps:
        return None

    submitted_counts: dict[str, int] = {}
    reviewed_by_reviewer: set[str] = set()
    for r in reviews:
        if r.submitted:
            submitted_counts[r.application_id] = submitted_counts.get(r.application_id, 0) + 1
        if r.reviewer_id == reviewer_id:
            reviewed_by_reviewer.add(r.application_id)

    last_assigned: dict[str, datetime] = {}
    for a in assignments:
        prev = last_assigned.get(a.application_id)
        if prev is None or a.assigned_at > prev:
            last_assigned[a.application_id] = a.assigned_at

    candidates = [app for app in apps if app.id not in reviewed_by_reviewer]
    if not candidates:
        return None

    def rank(app: Application) -> tuple[int, int, datetime, datetime]:
        count = submitted_counts.get(app.id, 0)
        below_target = 0 if count < min_reviews else 1
        assigned_time = last_assigned.get(app.id, app.submitted_at)
        return (below_target, count, assigned_time, app.submitted_at)

    selected = min(candidates, key=rank)
    return NextAssignment(application_id=selected.id, eval_form_url=selected.eval_form_url)
