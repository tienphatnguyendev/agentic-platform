create table if not exists model_aliases (
  alias text primary key,
  provider_model text not null,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists local_identities (
  actor_id text primary key,
  display_name text not null,
  role text not null,
  created_at timestamptz not null default now()
);

create table if not exists connectors (
  connector_name text primary key,
  connector_kind text not null,
  connector_mode text not null,
  enabled boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists prototypes (
  name text primary key,
  namespace text not null unique,
  display_name text not null,
  owner_actor_id text not null references local_identities(actor_id),
  model_alias text not null references model_aliases(alias),
  risk_level text not null check (risk_level in ('low', 'medium', 'high')),
  created_at timestamptz not null default now()
);

create table if not exists prototype_permissions (
  prototype_name text not null references prototypes(name),
  actor_id text not null references local_identities(actor_id),
  permission text not null,
  primary key (prototype_name, actor_id, permission)
);

create table if not exists prototype_connectors (
  prototype_name text not null references prototypes(name),
  connector_name text not null references connectors(connector_name),
  connector_action text not null,
  mode text not null check (mode in ('read', 'proposed_write', 'local_custom_event')),
  primary key (prototype_name, connector_name, connector_action)
);

create table if not exists evaluation_cases (
  case_id text primary key,
  prototype_name text not null references prototypes(name),
  case_name text not null,
  expected_behavior text not null,
  hard_failure boolean not null default true,
  created_at timestamptz not null default now()
);
