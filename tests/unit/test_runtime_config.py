import unittest

from agentic_platform.contracts.enums import Environment
from agentic_platform.runtime.config import (
    GatewayModelMode,
    RuntimeConfig,
    StoreBackend,
    load_runtime_config,
)


class RuntimeConfigTests(unittest.TestCase):
    def test_defaults_load_for_local_memory_mock_mode(self) -> None:
        config = load_runtime_config({})

        self.assertEqual(config.environment, Environment.DEV)
        self.assertEqual(config.store_backend, StoreBackend.MEMORY)
        self.assertEqual(config.gateway_model_mode, GatewayModelMode.MOCK)
        self.assertEqual(config.policy_version, "policy_v1")
        self.assertIsNone(config.supabase_url)
        self.assertIsNone(config.supabase_service_role_key)
        self.assertIsNone(config.mlflow_tracking_uri)

    def test_supabase_backend_requires_credentials(self) -> None:
        with self.assertRaises(ValueError):
            load_runtime_config(
                {
                    "PLATFORM_STORE_BACKEND": "supabase",
                    "SUPABASE_URL": "",
                    "SUPABASE_SERVICE_ROLE_KEY": "",
                }
            )

    def test_explicit_values_are_parsed(self) -> None:
        config = load_runtime_config(
            {
                "AGENTIC_ENVIRONMENT": "staging_uat",
                "PLATFORM_STORE_BACKEND": "supabase",
                "SUPABASE_URL": "https://project.supabase.co",
                "SUPABASE_SERVICE_ROLE_KEY": "service-role-key",
                "MLFLOW_TRACKING_URI": "http://mlflow.internal:5000",
                "GATEWAY_MODEL_MODE": "real",
                "POLICY_VERSION": "policy_2026_05",
            }
        )

        self.assertEqual(config.environment, Environment.STAGING_UAT)
        self.assertEqual(config.store_backend, StoreBackend.SUPABASE)
        self.assertEqual(config.gateway_model_mode, GatewayModelMode.REAL)
        self.assertEqual(config.supabase_url, "https://project.supabase.co")
        self.assertEqual(config.supabase_service_role_key, "service-role-key")
        self.assertEqual(config.mlflow_tracking_uri, "http://mlflow.internal:5000")
        self.assertEqual(config.policy_version, "policy_2026_05")

    def test_runtime_config_dataclass_can_be_constructed_directly(self) -> None:
        config = RuntimeConfig(
            environment=Environment.INTERNAL_PRODUCTION,
            store_backend=StoreBackend.MEMORY,
            supabase_url=None,
            supabase_service_role_key=None,
            mlflow_tracking_uri=None,
            gateway_model_mode=GatewayModelMode.MOCK,
            policy_version="policy_v2",
        )

        self.assertEqual(config.environment, Environment.INTERNAL_PRODUCTION)
        self.assertEqual(config.policy_version, "policy_v2")


if __name__ == "__main__":
    unittest.main()
