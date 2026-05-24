from __future__ import annotations

import uuid
from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any, Dict

from agentic_platform.storage.memory import InMemoryPlatformStore


def _serialize(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return _serialize(asdict(value))
    if isinstance(value, dict):
        return {key: _serialize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize(item) for item in value]
    return value


class SupabasePlatformStore(InMemoryPlatformStore):
    """Supabase-backed store that keeps an in-memory mirror for local workflows."""

    def __init__(self, client: Any) -> None:
        super().__init__()
        self.client = client
        self._supabase_writes_enabled = True
        self._pending_transitions: list = []

    def next_id(self, prefix: str) -> str:
        """Override to use UUIDs so IDs are globally unique across test runs and processes."""
        return f"{prefix}_{uuid.uuid4().hex}"

    @classmethod
    def from_credentials(cls, *, url: str, service_role_key: str) -> "SupabasePlatformStore":
        try:
            from supabase import create_client
        except ModuleNotFoundError as exc:
            raise RuntimeError("supabase package is required to use SupabasePlatformStore") from exc

        return cls(client=create_client(url, service_role_key))

    def _insert(self, table: str, payload: Dict[str, Any]) -> None:
        self.client.table(table).insert(_serialize(payload)).execute()

    def _upsert(self, table: str, payload: Dict[str, Any], *, on_conflict: str | None = None) -> None:
        query = self.client.table(table)
        serialized = _serialize(payload)
        if on_conflict:
            query.upsert(serialized, on_conflict=on_conflict).execute()
            return
        query.upsert(serialized).execute()

    def _update_existing(self, table: str, pk_column: str, payload: Dict[str, Any]) -> None:
        serialized = _serialize(payload)
        pk_value = serialized.get(pk_column)
        if pk_value is None:
            raise ValueError(f"Missing primary key {pk_column} for update on {table}")
        response = self.client.table(table).update(serialized).eq(pk_column, pk_value).select(pk_column).execute()
        if not getattr(response, "data", None):
            raise RuntimeError(f"Expected existing row in {table} for {pk_column}={pk_value}, but none matched")

    def create_workflow_run(self, **kwargs: Any):
        # Temporarily disable remote writes so the parent can build the in-memory
        # run (which also fires record_transition). We then persist the run row
        # first and replay the buffered transition, preserving FK ordering.
        self._supabase_writes_enabled = False
        try:
            run = super().create_workflow_run(**kwargs)
        finally:
            self._supabase_writes_enabled = True
        try:
            self._upsert("workflow_runs", asdict(run), on_conflict="workflow_run_id")
            # Flush transitions buffered while writes were disabled.
            for transition in self._pending_transitions:
                self._insert("workflow_state_transitions", asdict(transition))
        finally:
            self._pending_transitions.clear()
        return run

    def add_document(self, run, filename: str, content_type: str, content: bytes):
        record = super().add_document(run, filename, content_type, content)
        self._insert("documents", asdict(record))
        return record

    def add_chunk(self, document, text: str, order: int):
        chunk = super().add_chunk(document, text, order)
        self._insert("document_chunks", asdict(chunk))
        return chunk

    def update_processing_state(self, workflow_run_id: str, actor_id: str, next_state):
        super().update_processing_state(workflow_run_id, actor_id, next_state)
        self._update_existing("workflow_runs", "workflow_run_id", asdict(self.workflow_runs[workflow_run_id]))

    def update_review_status(self, workflow_run_id: str, actor_id: str, next_status, comment=None):
        review = super().update_review_status(workflow_run_id, actor_id, next_status, comment)
        self._update_existing("workflow_runs", "workflow_run_id", asdict(self.workflow_runs[workflow_run_id]))
        self._insert("review_records", asdict(review))
        return review

    def comment_on_review(self, workflow_run_id: str, actor_id: str, comment: str):
        review = super().comment_on_review(workflow_run_id, actor_id, comment)
        self._update_existing("workflow_runs", "workflow_run_id", asdict(self.workflow_runs[workflow_run_id]))
        self._insert("review_records", asdict(review))
        return review

    def mark_evaluation_candidate(self, workflow_run_id: str, actor_id: str, output_id: str):
        candidate = super().mark_evaluation_candidate(workflow_run_id, actor_id, output_id)
        self._update_existing("workflow_runs", "workflow_run_id", asdict(self.workflow_runs[workflow_run_id]))
        self._insert("evaluation_candidates", asdict(candidate))
        return candidate

    def record_model_call(self, record):
        super().record_model_call(record)
        self._insert("model_calls", asdict(record))

    def record_ai_output(self, output):
        super().record_ai_output(output)
        self._insert("ai_outputs", asdict(output))

    def record_evidence_link(self, link):
        super().record_evidence_link(link)
        self._insert("output_evidence_links", asdict(link))

    def record_transition(self, workflow_run_id: str, actor_id: str, field_name: str, previous_value: str, next_value: str, environment):
        super().record_transition(workflow_run_id, actor_id, field_name, previous_value, next_value, environment)
        if self._supabase_writes_enabled:
            self._insert("workflow_state_transitions", asdict(self.workflow_state_transitions[-1]))
        else:
            self._pending_transitions.append(self.workflow_state_transitions[-1])

    def create_write_action(self, **kwargs: Any):
        record = super().create_write_action(**kwargs)
        self._insert("write_action_records", asdict(record))
        return record

    def transition_write_action(self, **kwargs: Any):
        record = super().transition_write_action(**kwargs)
        self._update_existing("write_action_records", "write_action_id", asdict(record))
        return record

    def emit_audit(self, **kwargs: Any):
        event = super().emit_audit(**kwargs)
        self._insert("audit_events", asdict(event))
        return event
