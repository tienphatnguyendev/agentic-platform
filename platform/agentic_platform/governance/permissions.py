from dataclasses import dataclass
from typing import Tuple

from agentic_platform.contracts.enums import Environment, Permission
from agentic_platform.contracts.namespace import validate_namespace


@dataclass(frozen=True)
class PermissionAssignment:
    actor_id: str
    app_namespace: str
    environment: Environment
    permissions: Tuple[Permission, ...]

    def __post_init__(self) -> None:
        validate_namespace(self.app_namespace)

    def allows(self, *, actor_id: str, app_namespace: str, environment: Environment, permission: Permission) -> bool:
        return (
            self.actor_id == actor_id
            and self.app_namespace == app_namespace
            and self.environment == environment
            and permission in self.permissions
        )
