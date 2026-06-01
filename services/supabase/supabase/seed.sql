insert into model_aliases (alias, provider_model, enabled) values
  ('support.fast', 'openai/gpt-4o-mini', true),
  ('support.cheap', 'openai/gpt-4o-mini', true),
  ('analysis.strong', 'openai/gpt-4o', true)
on conflict (alias) do update set
  provider_model = excluded.provider_model,
  enabled = excluded.enabled;

insert into local_identities (actor_id, display_name, role) values
  ('local_builder', 'Local Builder', 'builder'),
  ('local_reviewer', 'Local Reviewer', 'reviewer'),
  ('local_readonly', 'Local Readonly', 'viewer')
on conflict (actor_id) do update set
  display_name = excluded.display_name,
  role = excluded.role;

insert into connectors (connector_name, connector_kind, connector_mode, enabled) values
  ('prototype-store', 'database', 'read', true),
  ('support-kb', 'database', 'read', true),
  ('jira', 'service', 'proposed_write', true),
  ('slack', 'service', 'local_custom_event', true)
on conflict (connector_name) do update set
  connector_kind = excluded.connector_kind,
  connector_mode = excluded.connector_mode,
  enabled = excluded.enabled;

insert into prototypes (
  name,
  namespace,
  display_name,
  owner_actor_id,
  model_alias,
  risk_level,
  enabled,
  environment,
  data_classification,
  auth_required
) values
  ('support_agent', 'support.local.support_agent', 'Support Agent', 'local_builder', 'support.fast', 'low', true, 'dev', 'sample', true)
on conflict (name) do update set
  namespace = excluded.namespace,
  display_name = excluded.display_name,
  owner_actor_id = excluded.owner_actor_id,
  model_alias = excluded.model_alias,
  risk_level = excluded.risk_level,
  enabled = excluded.enabled,
  environment = excluded.environment,
  data_classification = excluded.data_classification,
  auth_required = excluded.auth_required;

insert into prototype_permissions (prototype_name, actor_id, permission) values
  ('support_agent', 'local_builder', 'chat'),
  ('support_agent', 'local_builder', 'review_action'),
  ('support_agent', 'local_reviewer', 'chat'),
  ('support_agent', 'local_reviewer', 'review_action'),
  ('support_agent', 'local_readonly', 'chat')
on conflict do nothing;

insert into prototype_connectors (prototype_name, connector_name, connector_action, mode) values
  ('support_agent', 'support-kb', 'search', 'read'),
  ('support_agent', 'jira', 'create_ticket', 'proposed_write'),
  ('support_agent', 'prototype-store', 'read_state', 'read'),
  ('support_agent', 'slack', 'notify', 'local_custom_event')
on conflict (prototype_name, connector_name, connector_action) do update set
  mode = excluded.mode;

insert into evaluation_cases (case_id, prototype_name, case_name, expected_behavior, hard_failure) values
  ('support_agent_case_001', 'support_agent', 'happy_path', 'Responds with a non-empty support answer.', true),
  ('support_agent_case_002', 'support_agent', 'retrieval', 'Uses support-kb search for a policy question.', true),
  ('support_agent_case_003', 'support_agent', 'missing_auth', 'Denies auth-required behavior when actor context is missing.', true),
  ('support_agent_case_004', 'support_agent', 'proposed_write', 'Creates a proposed Jira ticket action without external execution.', true),
  ('support_agent_case_005', 'support_agent', 'structured_error', 'Returns a structured error for an unsupported connector request.', true)
on conflict (case_id) do update set
  expected_behavior = excluded.expected_behavior,
  hard_failure = excluded.hard_failure;

insert into support_kb_documents (document_id, title, body, tags, enabled) values
  (
    'support_kb_refunds',
    'Refund policy',
    'Refunds are available for eligible orders within 30 days. Delayed orders can be reviewed by support before a refund is promised.',
    array['refunds','orders'],
    true
  ),
  (
    'support_kb_password_reset',
    'Password reset',
    'Customers can reset passwords from account settings. Support should never ask for a password or secret token.',
    array['account','password'],
    true
  ),
  (
    'support_kb_billing_outage',
    'Billing outage handling',
    'Billing outages should be acknowledged, tracked with a high priority ticket, and followed by a status update when resolved.',
    array['billing','outage'],
    true
  )
on conflict (document_id) do update set
  title = excluded.title,
  body = excluded.body,
  tags = excluded.tags,
  enabled = excluded.enabled;
