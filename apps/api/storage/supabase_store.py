from __future__ import annotations

import os
from typing import Any
from uuid import uuid4

from supabase import Client, create_client

from apps.api.manifest import MetadataLookup, PrototypeManifest
from platform_sdk.errors import PlatformError


class SupabasePlatformStore(MetadataLookup):
    def __init__(self, client: Client) -> None:
        self.client = client

    @classmethod
    def from_env(cls) -> SupabasePlatformStore:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        if not url or not key:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required",
                component="supabase_store",
                retryable=True,
            )
        return cls(create_client(url, key))

    def owner_exists(self, actor_id: str) -> bool:
        response = self.client.table("local_identities").select("actor_id").eq("actor_id", actor_id).limit(1).execute()
        return bool(response.data)

    def model_alias_enabled(self, alias: str) -> bool:
        response = (
            self.client.table("model_aliases")
            .select("alias,enabled")
            .eq("alias", alias)
            .eq("enabled", True)
            .limit(1)
            .execute()
        )
        return bool(response.data)

    def connector_enabled(self, connector_name: str) -> bool:
        response = (
            self.client.table("connectors")
            .select("connector_name,enabled")
            .eq("connector_name", connector_name)
            .eq("enabled", True)
            .limit(1)
            .execute()
        )
        return bool(response.data)

    def list_prototypes(self) -> list[dict[str, Any]]:
        response = self.client.table("prototypes").select("*").order("name").execute()
        return response.data or []

    def version_by_fingerprint(self, prototype_name: str, fingerprint: str) -> dict[str, Any] | None:
        response = (
            self.client.table("prototype_versions")
            .select("*")
            .eq("prototype_name", prototype_name)
            .eq("fingerprint", fingerprint)
            .limit(1)
            .execute()
        )
        return response.data[0] if response.data else None

    def upsert_registration(
        self,
        manifest: PrototypeManifest,
        fingerprint: str,
        source_snapshot: dict[str, object],
        idempotent_version: dict[str, Any] | None,
    ) -> dict[str, Any]:
        version_id = idempotent_version["prototype_version_id"] if idempotent_version else f"version_{uuid4().hex}"
        route_id = f"route_{uuid4().hex}"
        key_ref = f"env:PLATFORM_LITELLM_VIRTUAL_KEY_{manifest.name.upper()}"
        prototype_payload = {
            "name": manifest.name,
            "namespace": manifest.namespace,
            "display_name": manifest.display_name,
            "owner_actor_id": manifest.owner,
            "model_alias": manifest.model_alias,
            "risk_level": manifest.risk_level,
            "enabled": True,
            "environment": manifest.environment,
            "data_classification": manifest.data_classification,
            "auth_required": manifest.auth_required,
        }
        active_version_payload = {**prototype_payload, "active_version_id": version_id}
        initial_payload = active_version_payload if idempotent_version else prototype_payload

        if not idempotent_version:
            self.client.table("prototypes").upsert(initial_payload, on_conflict="name").execute()

            self.client.table("prototype_versions").insert(
                {
                    "prototype_version_id": version_id,
                    "prototype_name": manifest.name,
                    "namespace": manifest.namespace,
                    "fingerprint": fingerprint,
                    "manifest_snapshot": manifest.model_dump(mode="json"),
                    "source_snapshot": source_snapshot,
                    "status": "active",
                }
            ).execute()

            self.client.table("prototype_model_routes").insert(
                {
                    "route_id": route_id,
                    "prototype_name": manifest.name,
                    "prototype_version_id": version_id,
                    "model_alias": manifest.model_alias,
                    "litellm_virtual_key_ref": key_ref,
                    "enabled": True,
                }
            ).execute()

            for tool in manifest.tools:
                self.client.table("prototype_tools").insert(
                    {
                        "prototype_tool_id": f"tool_{uuid4().hex}",
                        "prototype_name": manifest.name,
                        "prototype_version_id": version_id,
                        "tool_name": tool.name,
                        "tool_kind": tool.kind,
                        "tool_mode": tool.mode,
                        "connector_name": tool.connector_name,
                        "connector_action": tool.connector_action,
                    }
                ).execute()
        else:
            self.client.table("prototypes").upsert(initial_payload, on_conflict="name").execute()

        self.client.table("prototypes").update({"active_version_id": version_id}).eq("name", manifest.name).execute()

        route = self.route_for_version(version_id)
        return {
            "prototype_version_id": version_id,
            "route_id": route["route_id"],
            "litellm_virtual_key_ref": route["litellm_virtual_key_ref"],
        }

    def route_for_version(self, version_id: str) -> dict[str, Any]:
        response = (
            self.client.table("prototype_model_routes")
            .select("*")
            .eq("prototype_version_id", version_id)
            .eq("enabled", True)
            .limit(1)
            .execute()
        )
        if not response.data:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="No enabled model route exists for prototype version",
                component="supabase_store",
                retryable=False,
                details={"prototype_version_id": version_id},
            )
        return response.data[0]

    def insert_audit_event(self, event: dict[str, Any]) -> str:
        audit_event_id = event.get("audit_event_id") or f"audit_{uuid4().hex}"
        row = {"audit_event_id": audit_event_id, **event}
        self.client.table("audit_events").insert(row).execute()
        return audit_event_id
