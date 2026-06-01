create table if not exists evaluation_runs (
  evaluation_run_id text primary key,
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  environment text not null default 'dev',
  status text not null check (status in ('pending', 'running', 'passed', 'failed', 'error')),
  case_count integer not null default 0 check (case_count >= 0),
  pass_count integer not null default 0 check (pass_count >= 0),
  fail_count integer not null default 0 check (fail_count >= 0),
  error_count integer not null default 0 check (error_count >= 0),
  pass_rate numeric not null default 0 check (pass_rate >= 0 and pass_rate <= 1),
  latency_min_ms integer check (latency_min_ms is null or latency_min_ms >= 0),
  latency_p50_ms integer check (latency_p50_ms is null or latency_p50_ms >= 0),
  latency_p95_ms integer check (latency_p95_ms is null or latency_p95_ms >= 0),
  latency_max_ms integer check (latency_max_ms is null or latency_max_ms >= 0),
  reason_code_counts jsonb not null default '{}'::jsonb,
  mlflow_experiment_id text,
  mlflow_run_id text,
  mlflow_dataset_id text,
  summary_snapshot jsonb not null default '{}'::jsonb,
  error_code text,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  check (completed_at is null or completed_at >= started_at),
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace)
);

create table if not exists evaluation_items (
  evaluation_item_id text primary key,
  evaluation_run_id text not null references evaluation_runs(evaluation_run_id),
  case_id text not null,
  case_name text not null,
  case_type text not null check (case_type in ('happy_path', 'retrieval', 'missing_auth', 'proposed_write', 'structured_error')),
  prototype_run_id text references prototype_runs(prototype_run_id),
  trace_id text,
  mlflow_run_id text,
  mlflow_trace_id text,
  status text not null check (status in ('passed', 'failed', 'error')),
  hard_failure boolean not null default true,
  latency_ms integer check (latency_ms is null or latency_ms >= 0),
  reason_codes jsonb not null default '[]'::jsonb,
  score_summary jsonb not null default '{}'::jsonb,
  expectations_snapshot jsonb not null default '{}'::jsonb,
  output_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (evaluation_run_id, case_id)
);

create table if not exists evaluation_scores (
  evaluation_score_id text primary key,
  evaluation_item_id text not null references evaluation_items(evaluation_item_id),
  scorer_name text not null,
  scorer_kind text not null check (scorer_kind in ('mlflow_builtin', 'mlflow_custom', 'platform_contract')),
  score_value numeric check (score_value is null or (score_value >= 0 and score_value <= 1)),
  passed boolean not null,
  rationale_redacted text,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (evaluation_item_id, scorer_name)
);

create table if not exists dashboard_metric_snapshots (
  dashboard_metric_snapshot_id text primary key,
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  environment text not null default 'dev',
  window_start timestamptz not null,
  window_end timestamptz not null,
  metric_name text not null,
  metric_value numeric not null check (metric_value >= 0),
  metric_unit text not null,
  dimensions jsonb not null default '{}'::jsonb,
  source text not null,
  created_at timestamptz not null default now(),
  check (window_end >= window_start),
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace)
);

create or replace function ensure_evaluation_item_run_matches()
returns trigger
language plpgsql
as $$
declare
  run_matches boolean;
begin
  if new.prototype_run_id is null then
    return new;
  end if;

  select
    prototype_runs.prototype_name = evaluation_runs.prototype_name
    and prototype_runs.prototype_namespace = evaluation_runs.prototype_namespace
    and prototype_runs.prototype_version_id = evaluation_runs.prototype_version_id
    and prototype_runs.environment = evaluation_runs.environment
  into run_matches
  from evaluation_runs
  join prototype_runs on prototype_runs.prototype_run_id = new.prototype_run_id
  where evaluation_runs.evaluation_run_id = new.evaluation_run_id;

  if coalesce(run_matches, false) is false then
    raise exception 'evaluation item prototype_run_id must match evaluation run prototype/version/environment';
  end if;

  return new;
end;
$$;

drop trigger if exists trg_evaluation_item_run_matches on evaluation_items;
create trigger trg_evaluation_item_run_matches
  before insert or update of evaluation_run_id, prototype_run_id on evaluation_items
  for each row
  execute function ensure_evaluation_item_run_matches();

alter table evaluation_runs enable row level security;
alter table evaluation_items enable row level security;
alter table evaluation_scores enable row level security;
alter table dashboard_metric_snapshots enable row level security;

create index if not exists idx_evaluation_runs_prototype_status
  on evaluation_runs (prototype_name, status, started_at desc);

create index if not exists idx_evaluation_items_run
  on evaluation_items (evaluation_run_id, created_at);

create index if not exists idx_evaluation_items_prototype_run
  on evaluation_items (prototype_run_id);

create index if not exists idx_evaluation_scores_item
  on evaluation_scores (evaluation_item_id, scorer_name);

create index if not exists idx_dashboard_metric_snapshots_lookup
  on dashboard_metric_snapshots (prototype_name, metric_name, window_end desc);
