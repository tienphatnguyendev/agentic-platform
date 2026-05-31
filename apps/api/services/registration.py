from __future__ import annotations

from pathlib import Path

from apps.api.fingerprints import fingerprint_prototype
from apps.api.manifest import ManifestLookup, load_and_validate_manifest
from apps.api.prototype_loader import dry_run_import
from apps.api.storage.supabase_store import SupabasePlatformStore
from platform_sdk.errors import PlatformError


class RegistrationService:
    def __init__(self, store: SupabasePlatformStore, prototypes_root: Path) -> None:
        self.store = store
        self.prototypes_root = prototypes_root

    def list_prototypes(self) -> list[dict[str, object]]:
        try:
            rows = self.store.list_prototypes()
            prototypes = []
            for row in rows:
                active_version_id = row.get("active_version_id")
                active_version = self.store.version_by_id(active_version_id) if active_version_id else None
                prototypes.append(
                    {
                        "name": row["name"],
                        "namespace": row["namespace"],
                        "display_name": row["display_name"],
                        "owner": row["owner_actor_id"],
                        "environment": row.get("environment", "dev"),
                        "risk_level": row["risk_level"],
                        "enabled": row.get("enabled", True),
                        "active_version_id": active_version_id,
                        "fingerprint": active_version["fingerprint"] if active_version else None,
                        "model_alias": row["model_alias"],
                        "latest_registration_status": active_version["status"] if active_version else "seeded",
                    }
                )
            return prototypes
        except PlatformError:
            raise
        except Exception as exc:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="Prototype listing failed",
                component="registration",
                retryable=True,
            ) from exc

    def register(self, name: str) -> dict[str, object]:
        try:
            prototype_root = self.prototypes_root / name
            manifest = load_and_validate_manifest(prototype_root, ManifestLookup(self.store))
            fingerprint = fingerprint_prototype(prototype_root)
            existing = self.store.version_by_fingerprint(manifest.name, fingerprint.fingerprint)
            dry_run_import(prototype_root)
            registration = self.store.upsert_registration(
                manifest=manifest,
                fingerprint=fingerprint.fingerprint,
                source_snapshot=fingerprint.source_snapshot,
                idempotent_version=existing,
            )
            audit_event_id = self.store.insert_audit_event(
                {
                    "event_type": "prototype.registration",
                    "prototype_name": manifest.name,
                    "prototype_namespace": manifest.namespace,
                    "prototype_version_id": registration["prototype_version_id"],
                    "actor_id": manifest.owner,
                    "environment": manifest.environment,
                    "status": "succeeded",
                    "metadata_snapshot": {
                        "schema_version": "1",
                        "fingerprint": fingerprint.fingerprint,
                        "idempotent": existing is not None,
                    },
                }
            )
            return {
                "name": manifest.name,
                "namespace": manifest.namespace,
                "prototype_version_id": registration["prototype_version_id"],
                "fingerprint": fingerprint.fingerprint,
                "idempotent": existing is not None,
                "model_alias": manifest.model_alias,
                "litellm_virtual_key_ref": registration["litellm_virtual_key_ref"],
                "audit_event_id": audit_event_id,
                "warnings": [],
            }
        except PlatformError:
            raise
        except Exception as exc:
            raise PlatformError(
                error_code="CONFIGURATION_ERROR",
                message="Prototype registration failed",
                component="registration",
                retryable=True,
                details={"prototype_name": name},
            ) from exc
