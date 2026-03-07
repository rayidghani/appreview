-- Parameter: :reviewer_id
-- Returns one app to review, prioritizing applications with <2 completed reviews.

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
        and r2.reviewer_id = :reviewer_id
    )
)
select id, eval_form_url
from eligible
order by
  case when submitted_reviews < 2 then 0 else 1 end,
  submitted_reviews asc,
  coalesce(last_assigned_at, submitted_at) asc,
  submitted_at asc
limit 1;
