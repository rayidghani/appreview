-- Core tables for application assignment and review tracking.

create table if not exists applications (
  id text primary key,
  applicant_name text not null,
  eval_form_url text not null,
  cv_url text,
  transcript_url text,
  recommendation_bundle_url text,
  submitted_at timestamptz not null default now(),
  active boolean not null default true
);

create table if not exists reviewers (
  id text primary key,
  email text unique not null,
  display_name text not null,
  active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists review_assignments (
  id bigserial primary key,
  reviewer_id text not null references reviewers(id),
  application_id text not null references applications(id),
  assigned_at timestamptz not null default now(),
  unique (reviewer_id, application_id)
);

create table if not exists reviews (
  id bigserial primary key,
  reviewer_id text not null references reviewers(id),
  application_id text not null references applications(id),
  jotform_submission_id text unique,
  submitted boolean not null default false,
  created_at timestamptz not null default now(),
  submitted_at timestamptz,
  unique (reviewer_id, application_id)
);

create index if not exists idx_reviews_app_submitted on reviews(application_id, submitted);
create index if not exists idx_assignments_app_time on review_assignments(application_id, assigned_at);
