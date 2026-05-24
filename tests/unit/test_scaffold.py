import json
import pathlib
import unittest

from app.main import SimpleApp, create_app, health_payload


ROOT = pathlib.Path(__file__).resolve().parents[2]


class ScaffoldTests(unittest.TestCase):
    def test_backend_health_payload_identifies_platform_runtime(self) -> None:
        payload = health_payload()

        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["service"], "agentic-platform-api")
        self.assertEqual(payload["source_of_truth"], "supabase")
        self.assertEqual(payload["evidence_layer"], "mlflow")

    def test_backend_app_exposes_health_route_even_without_fastapi(self) -> None:
        app = create_app(force_simple=True)

        self.assertIsInstance(app, SimpleApp)
        self.assertEqual(app.routes["/health"](), health_payload())

    def test_non_secret_profile_and_policy_fixtures_exist(self) -> None:
        profile = json.loads((ROOT / "configs/profiles/document_review_profiles.json").read_text())
        policy = json.loads((ROOT / "configs/policies/dev_policy.json").read_text())

        self.assertIn("subscription_document_checking", [item["profile_id"] for item in profile["profiles"]])
        self.assertEqual(policy["environment"], "dev")
        self.assertNotIn("api_key", json.dumps(policy).lower())

    def test_docker_and_ci_skeletons_exist(self) -> None:
        self.assertTrue((ROOT / "infra/Dockerfile").exists())
        self.assertTrue((ROOT / "infra/docker-compose.yml").exists())
        self.assertTrue((ROOT / ".github/workflows/ci.yml").exists())

    def test_ci_secret_scan_is_blocking(self) -> None:
        workflow = (ROOT / ".github/workflows/ci.yml").read_text()

        self.assertIn("Secret scan high-confidence patterns", workflow)
        self.assertNotIn("|| true", workflow)

    def test_env_example_includes_runtime_config_contract(self) -> None:
        env_example = (ROOT / ".env.example").read_text()

        self.assertIn("AGENTIC_ENVIRONMENT=", env_example)
        self.assertIn("PLATFORM_STORE_BACKEND=", env_example)
        self.assertIn("SUPABASE_URL=", env_example)
        self.assertIn("SUPABASE_SERVICE_ROLE_KEY=", env_example)
        self.assertIn("MLFLOW_TRACKING_URI=", env_example)
        self.assertIn("GATEWAY_MODEL_MODE=", env_example)
        self.assertIn("POLICY_VERSION=", env_example)

    def test_docker_compose_uses_env_driven_runtime_contract(self) -> None:
        compose = (ROOT / "infra/docker-compose.yml").read_text()

        self.assertIn("AGENTIC_ENVIRONMENT: ${AGENTIC_ENVIRONMENT:-dev}", compose)
        self.assertIn("PLATFORM_STORE_BACKEND: ${PLATFORM_STORE_BACKEND:-memory}", compose)
        self.assertIn("SUPABASE_URL: ${SUPABASE_URL:-}", compose)
        self.assertIn("SUPABASE_SERVICE_ROLE_KEY: ${SUPABASE_SERVICE_ROLE_KEY:-}", compose)
        self.assertIn("MLFLOW_TRACKING_URI: ${MLFLOW_TRACKING_URI:-}", compose)
        self.assertIn("GATEWAY_MODEL_MODE: ${GATEWAY_MODEL_MODE:-mock}", compose)
        self.assertIn("POLICY_VERSION: ${POLICY_VERSION:-policy_v1}", compose)


if __name__ == "__main__":
    unittest.main()
