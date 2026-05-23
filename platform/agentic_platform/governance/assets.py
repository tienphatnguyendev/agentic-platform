from dataclasses import dataclass
from typing import Tuple

from agentic_platform.contracts.enums import AssetLifecycleState
from agentic_platform.contracts.namespace import validate_namespace


LIFECYCLE_TRANSITIONS = {
    AssetLifecycleState.DRAFT: {AssetLifecycleState.READY_FOR_UAT},
    AssetLifecycleState.READY_FOR_UAT: {AssetLifecycleState.APPROVED_FOR_PRODUCTION},
    AssetLifecycleState.APPROVED_FOR_PRODUCTION: {AssetLifecycleState.DEPRECATED, AssetLifecycleState.SUPERSEDED},
    AssetLifecycleState.DEPRECATED: {AssetLifecycleState.RETIRED},
    AssetLifecycleState.SUPERSEDED: set(),
    AssetLifecycleState.RETIRED: set(),
}


@dataclass(frozen=True)
class GovernedAssetRecord:
    namespace: str
    lifecycle_state: AssetLifecycleState
    owner_actor_ids: Tuple[str, ...]

    def __post_init__(self) -> None:
        validate_namespace(self.namespace)
        if not self.owner_actor_ids:
            raise ValueError("At least one owner is required")


def transition_asset_lifecycle(current: AssetLifecycleState, next_state: AssetLifecycleState) -> AssetLifecycleState:
    if next_state not in LIFECYCLE_TRANSITIONS[current]:
        raise ValueError(f"Invalid asset lifecycle transition from {current.value} to {next_state.value}")
    return next_state
