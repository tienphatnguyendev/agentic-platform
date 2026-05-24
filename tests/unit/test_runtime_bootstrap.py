import unittest

from agentic_platform.contracts.enums import Environment
from agentic_platform.runtime.bootstrap import build_gateway_service
from agentic_platform.runtime.config import GatewayModelMode, RuntimeConfig, StoreBackend
from agentic_platform.storage.memory import InMemoryPlatformStore


class RuntimeBootstrapTests(unittest.TestCase):
    def test_gateway_uses_mock_model_mode_by_default(self) -> None:
        config = RuntimeConfig(
            environment=Environment.DEV,
            store_backend=StoreBackend.MEMORY,
            supabase_url=None,
            supabase_service_role_key=None,
            mlflow_tracking_uri=None,
            gateway_model_mode=GatewayModelMode.MOCK,
            policy_version="policy_v1",
        )
        store = InMemoryPlatformStore()

        gateway = build_gateway_service(config, store)

        self.assertEqual(gateway.model_provider.mode, "mock")

    def test_gateway_can_switch_to_real_mode_provider_without_contract_change(self) -> None:
        config = RuntimeConfig(
            environment=Environment.STAGING_UAT,
            store_backend=StoreBackend.MEMORY,
            supabase_url=None,
            supabase_service_role_key=None,
            mlflow_tracking_uri="http://mlflow.internal:5000",
            gateway_model_mode=GatewayModelMode.REAL,
            policy_version="policy_v2",
        )
        store = InMemoryPlatformStore()

        gateway = build_gateway_service(config, store)

        self.assertEqual(gateway.model_provider.mode, "real")


if __name__ == "__main__":
    unittest.main()
