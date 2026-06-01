do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'prototype_runs_evidence_identity_key'
      and conrelid = 'prototype_runs'::regclass
  ) then
    alter table prototype_runs
      add constraint prototype_runs_evidence_identity_key
      unique (
        prototype_run_id,
        prototype_name,
        prototype_namespace,
        prototype_version_id,
        actor_id,
        trace_id,
        environment
      );
  end if;
end $$;

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'chat_messages_message_run_key'
      and conrelid = 'chat_messages'::regclass
  ) then
    alter table chat_messages
      add constraint chat_messages_message_run_key
      unique (message_id, prototype_run_id);
  end if;
end $$;

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'prototype_tools_connector_action_mode_key'
      and conrelid = 'prototype_tools'::regclass
  ) then
    alter table prototype_tools
      add constraint prototype_tools_connector_action_mode_key
      unique (
        prototype_version_id,
        prototype_name,
        connector_name,
        connector_action,
        tool_name,
        tool_mode
      );
  end if;
end $$;

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'prototype_connectors_connector_action_mode_key'
      and conrelid = 'prototype_connectors'::regclass
  ) then
    alter table prototype_connectors
      add constraint prototype_connectors_connector_action_mode_key
      unique (prototype_name, connector_name, connector_action, mode);
  end if;
end $$;

create table if not exists tool_calls (
  tool_call_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  trace_id text not null,
  environment text not null default 'dev',
  connector_name text not null references connectors(connector_name),
  connector_action text not null,
  tool_name text not null,
  tool_mode text not null check (tool_mode in ('read', 'proposed_write', 'local_custom_event')),
  status text not null check (status in ('attempted', 'succeeded', 'failed', 'denied')),
  error_code text,
  input_snapshot jsonb not null default '{}'::jsonb,
  output_snapshot jsonb not null default '{}'::jsonb,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  unique (tool_call_id, prototype_run_id),
  foreign key (
    prototype_run_id,
    prototype_name,
    prototype_namespace,
    prototype_version_id,
    actor_id,
    trace_id,
    environment
  ) references prototype_runs(
    prototype_run_id,
    prototype_name,
    prototype_namespace,
    prototype_version_id,
    actor_id,
    trace_id,
    environment
  ),
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace),
  foreign key (
    prototype_version_id,
    prototype_name,
    connector_name,
    connector_action,
    tool_name,
    tool_mode
  ) references prototype_tools(
    prototype_version_id,
    prototype_name,
    connector_name,
    connector_action,
    tool_name,
    tool_mode
  )
);

create table if not exists service_actions (
  service_action_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  trace_id text not null,
  environment text not null default 'dev',
  connector_name text not null references connectors(connector_name),
  connector_action text not null,
  connector_mode text not null default 'proposed_write' check (connector_mode = 'proposed_write'),
  tool_call_id text,
  status text not null check (status in ('proposed', 'confirmed_local_only', 'rejected', 'expired', 'failed')),
  action_summary text not null,
  payload_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  foreign key (
    prototype_run_id,
    prototype_name,
    prototype_namespace,
    prototype_version_id,
    actor_id,
    trace_id,
    environment
  ) references prototype_runs(
    prototype_run_id,
    prototype_name,
    prototype_namespace,
    prototype_version_id,
    actor_id,
    trace_id,
    environment
  ),
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace),
  foreign key (prototype_name, connector_name, connector_action, connector_mode)
    references prototype_connectors(prototype_name, connector_name, connector_action, mode),
  foreign key (tool_call_id, prototype_run_id)
    references tool_calls(tool_call_id, prototype_run_id)
);

create table if not exists service_action_decisions (
  service_action_decision_id text primary key,
  service_action_id text not null references service_actions(service_action_id),
  reviewer_actor_id text not null references local_identities(actor_id),
  decision text not null check (decision in ('confirm_local_only', 'reject')),
  reason_redacted text,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  audit_event_id text references audit_events(audit_event_id),
  created_at timestamptz not null default now()
);

create table if not exists feedback_events (
  feedback_event_id text primary key,
  prototype_run_id text not null references prototype_runs(prototype_run_id),
  prototype_name text not null,
  prototype_namespace text not null,
  prototype_version_id text not null,
  actor_id text not null references local_identities(actor_id),
  trace_id text not null,
  environment text not null default 'dev',
  message_id text,
  rating text not null check (rating in ('thumbs_up', 'thumbs_down', 'neutral')),
  comment_redacted text,
  is_eval_candidate boolean not null default false,
  metadata_snapshot jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  foreign key (
    prototype_run_id,
    prototype_name,
    prototype_namespace,
    prototype_version_id,
    actor_id,
    trace_id,
    environment
  ) references prototype_runs(
    prototype_run_id,
    prototype_name,
    prototype_namespace,
    prototype_version_id,
    actor_id,
    trace_id,
    environment
  ),
  foreign key (prototype_version_id, prototype_name, prototype_namespace)
    references prototype_versions(prototype_version_id, prototype_name, namespace),
  foreign key (message_id, prototype_run_id)
    references chat_messages(message_id, prototype_run_id)
);

create table if not exists support_kb_documents (
  document_id text primary key,
  title text not null,
  body text not null,
  tags text[] not null default '{}',
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

alter table tool_calls enable row level security;
alter table service_actions enable row level security;
alter table service_action_decisions enable row level security;
alter table feedback_events enable row level security;
alter table support_kb_documents enable row level security;

create index if not exists idx_tool_calls_run
  on tool_calls (prototype_run_id, started_at);

create index if not exists idx_tool_calls_connector
  on tool_calls (prototype_version_id, connector_name, connector_action);

create index if not exists idx_service_actions_run
  on service_actions (prototype_run_id, created_at);

create index if not exists idx_service_actions_status
  on service_actions (status, created_at);

create index if not exists idx_service_action_decisions_action
  on service_action_decisions (service_action_id, created_at);

create index if not exists idx_feedback_events_run
  on feedback_events (prototype_run_id, created_at);

create index if not exists idx_feedback_events_eval_candidate
  on feedback_events (is_eval_candidate, created_at);

create index if not exists idx_support_kb_documents_enabled
  on support_kb_documents (enabled, created_at);

create or replace function decide_service_action_transaction(
  p_service_action_id text,
  p_new_status text,
  p_audit_event_id text,
  p_audit_event jsonb,
  p_decision_id text,
  p_reviewer_actor_id text,
  p_decision text,
  p_reason_redacted text,
  p_decision_metadata_snapshot jsonb
)
returns table(audit_event_id text, service_action_decision_id text)
language plpgsql
security definer
set search_path = public
as $$
begin
  update service_actions
     set status = p_new_status,
         decided_at = now()
   where service_action_id = p_service_action_id
     and status = 'proposed';

  if not found then
    raise exception 'service action % is no longer pending review', p_service_action_id
      using errcode = 'P0001';
  end if;

  insert into audit_events (
    audit_event_id,
    event_type,
    prototype_name,
    prototype_namespace,
    prototype_version_id,
    prototype_run_id,
    actor_id,
    trace_id,
    environment,
    status,
    error_code,
    metadata_snapshot
  ) values (
    p_audit_event_id,
    p_audit_event->>'event_type',
    p_audit_event->>'prototype_name',
    p_audit_event->>'prototype_namespace',
    p_audit_event->>'prototype_version_id',
    p_audit_event->>'prototype_run_id',
    p_audit_event->>'actor_id',
    p_audit_event->>'trace_id',
    coalesce(p_audit_event->>'environment', 'dev'),
    p_audit_event->>'status',
    p_audit_event->>'error_code',
    coalesce(p_audit_event->'metadata_snapshot', '{}'::jsonb)
  );

  insert into service_action_decisions (
    service_action_decision_id,
    service_action_id,
    reviewer_actor_id,
    decision,
    reason_redacted,
    metadata_snapshot,
    audit_event_id
  ) values (
    p_decision_id,
    p_service_action_id,
    p_reviewer_actor_id,
    p_decision,
    p_reason_redacted,
    coalesce(p_decision_metadata_snapshot, '{}'::jsonb),
    p_audit_event_id
  );

  return query select p_audit_event_id, p_decision_id;
end;
$$;

revoke all on function decide_service_action_transaction(
  text, text, text, jsonb, text, text, text, text, jsonb
) from public;
grant execute on function decide_service_action_transaction(
  text, text, text, jsonb, text, text, text, text, jsonb
) to service_role;
