alter table prototypes
  add column if not exists enabled boolean not null default true,
  add column if not exists environment text not null default 'dev',
  add column if not exists data_classification text not null default 'sample',
  add column if not exists auth_required boolean not null default true,
  add column if not exists active_version_id text;

create table if not exists prototype_versions (
  prototype_version_id text primary key,
  prototype_name text not null references prototypes(name),
  namespace text not null,
  fingerprint text not null,
  manifest_snapshot jsonb not null,
  source_snapshot jsonb not null,
  status text not null check (status in ('active', 'inactive', 'registration_failed')),
  created_at timestamptz not null default now(),
  registered_at timestamptz not null default now(),
  unique (prototype_version_id, prototype_name),
  unique (prototype_version_id, prototype_name, namespace),
  unique (prototype_name, fingerprint)
);

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'prototypes_active_version_fk'
      and conrelid = 'prototypes'::regclass
  ) then
    alter table prototypes
      add constraint prototypes_active_version_fk
      foreign key (active_version_id, name)
      references prototype_versions(prototype_version_id, prototype_name)
      deferrable initially deferred;
  end if;
end $$;

create table if not exists prototype_model_routes (
  route_id text primary key,
  prototype_name text not null,
  prototype_version_id text not null,
  model_alias text not null references model_aliases(alias),
  litellm_virtual_key_ref text not null,
  enabled boolean not null default true,
  created_at timestamptz not null default now(),
  foreign key (prototype_version_id, prototype_name)
    references prototype_versions(prototype_version_id, prototype_name),
  unique (route_id, prototype_name, prototype_version_id, model_alias),
  unique (route_id, prototype_version_id, model_alias, litellm_virtual_key_ref)
);

create table if not exists prototype_tools (
  prototype_tool_id text primary key,
  prototype_name text not null,
  prototype_version_id text not null,
  tool_name text not null,
  tool_kind text not null check (tool_kind in ('database', 'service', 'event')),
  tool_mode text not null check (tool_mode in ('read', 'proposed_write', 'local_custom_event')),
  connector_name text not null references connectors(connector_name),
  connector_action text not null,
  created_at timestamptz not null default now(),
  foreign key (prototype_version_id, prototype_name)
    references prototype_versions(prototype_version_id, prototype_name),
  unique (prototype_version_id, tool_name)
);

create table if not exists local_sessions (
  session_id text primary key,
  actor_id text not null references local_identities(actor_id),
  environment text not null default 'dev',
  created_at timestamptz not null default now(),
  expires_at timestamptz,
  unique (session_id, actor_id)
);

create table if not exists prototype_runs (
  prototype_run_id text primary key,
  trace_id text not null,
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  session_id text not null,
  environment text not null default 'dev',
  model_alias text not null references model_aliases(alias),
  route_id text not null,
  status text not null check (status in ('created', 'running', 'succeeded', 'failed', 'cancelled')),
  error_code text,
  mlflow_run_id text,
  mlflow_trace_id text,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace),
  foreign key (session_id, actor_id)
    references local_sessions(session_id, actor_id),
  foreign key (route_id, prototype_name, prototype_version_id, model_alias)
    references prototype_model_routes(route_id, prototype_name, prototype_version_id, model_alias),
  unique (prototype_run_id, prototype_version_id, actor_id, trace_id, model_alias, route_id)
);

create table if not exists chat_messages (
  message_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  role text not null check (role in ('user', 'assistant', 'system', 'tool')),
  content_redacted text not null,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  status text not null check (status in ('created', 'succeeded', 'failed')),
  error_code text,
  created_at timestamptz not null default now()
);

create table if not exists model_calls (
  model_call_id text primary key,
  prototype_run_id text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  trace_id text not null,
  model_alias text not null references model_aliases(alias),
  route_id text not null,
  litellm_virtual_key_ref text not null,
  litellm_request_id text,
  status text not null check (status in ('attempted', 'succeeded', 'failed', 'denied')),
  error_code text,
  request_metadata jsonb not null default '{}'::jsonb,
  response_metadata jsonb not null default '{}'::jsonb,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  foreign key (prototype_run_id, prototype_version_id, actor_id, trace_id, model_alias, route_id)
    references prototype_runs(prototype_run_id, prototype_version_id, actor_id, trace_id, model_alias, route_id),
  foreign key (route_id, prototype_version_id, model_alias, litellm_virtual_key_ref)
    references prototype_model_routes(route_id, prototype_version_id, model_alias, litellm_virtual_key_ref)
);

create table if not exists audit_events (
  audit_event_id text primary key,
  event_type text not null,
  prototype_name text,
  prototype_namespace text,
  prototype_version_id text,
  prototype_run_id text,
  actor_id text,
  trace_id text,
  environment text not null default 'dev',
  status text not null check (status in ('attempted', 'succeeded', 'failed', 'denied')),
  error_code text,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table prototype_versions enable row level security;
alter table prototype_model_routes enable row level security;
alter table prototype_tools enable row level security;
alter table local_sessions enable row level security;
alter table prototype_runs enable row level security;
alter table chat_messages enable row level security;
alter table model_calls enable row level security;
alter table audit_events enable row level security;

create index if not exists idx_prototype_versions_name_status
  on prototype_versions (prototype_name, status);

create index if not exists idx_prototype_model_routes_version
  on prototype_model_routes (prototype_version_id, enabled);

create unique index if not exists idx_prototype_model_routes_enabled_version_alias
  on prototype_model_routes (prototype_version_id, model_alias)
  where enabled is true;

create index if not exists idx_prototype_runs_version
  on prototype_runs (prototype_version_id, started_at desc);

create index if not exists idx_chat_messages_run
  on chat_messages (prototype_run_id, created_at);

create index if not exists idx_model_calls_run
  on model_calls (prototype_run_id, started_at);

create index if not exists idx_audit_events_run
  on audit_events (prototype_run_id, created_at);
