from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


def read(path: str) -> str:
    return (ROOT / path).read_text()


def test_compose_defines_required_services_and_localhost_ports() -> None:
    compose = read("compose.yaml")

    for service in (
        "litellm-postgres",
        "litellm",
        "mlflow",
        "prometheus",
        "grafana",
        "api",
        "streamlit",
    ):
        assert f"  {service}:" in compose

    for binding in (
        "127.0.0.1:4000:4000",
        "127.0.0.1:5000:5000",
        "127.0.0.1:9090:9090",
        "127.0.0.1:3000:3000",
        "127.0.0.1:8000:8000",
        "127.0.0.1:8501:8501",
    ):
        assert binding in compose


def test_dockerfile_platform_sdk_copy_source_is_tracked_package() -> None:
    dockerfile = read("Dockerfile")

    assert "COPY platform_sdk" in dockerfile
    assert (ROOT / "platform_sdk" / "__init__.py").is_file()


def test_compose_keeps_supabase_url_local_even_with_host_env_file() -> None:
    compose = read("compose.yaml")

    assert "SUPABASE_URL: http://host.docker.internal:54321" in compose
    assert "${SUPABASE_URL" not in compose


def test_litellm_config_seeds_model_aliases_without_provider_keys() -> None:
    config = read("services/litellm/config.yaml")
    for alias in ("support.fast", "support.cheap", "analysis.strong"):
        assert f"model_name: {alias}" in config
    assert "sk-" not in config
    assert "OPENAI_API_KEY" in config


def test_prometheus_scrapes_litellm_and_platform_api() -> None:
    prometheus = read("services/monitoring/prometheus.yml")
    assert "litellm:4000" in prometheus
    assert "api:8000" in prometheus


def test_stack_yaml_files_parse_when_yaml_is_available() -> None:
    yaml = pytest.importorskip("yaml")
    for path in (
        "compose.yaml",
        "services/litellm/config.yaml",
        "services/monitoring/prometheus.yml",
        "services/monitoring/grafana/provisioning/datasources/prometheus.yml",
    ):
        assert yaml.safe_load(read(path))


def test_supabase_seed_contains_required_identities_connectors_and_eval_cases() -> None:
    seed = read("services/supabase/supabase/seed.sql")
    for identity in ("local_builder", "local_reviewer", "local_readonly"):
        assert identity in seed
    for connector in ("prototype-store", "support-kb", "jira", "slack"):
        assert connector in seed
    for alias in ("support.fast", "support.cheap", "analysis.strong"):
        assert alias in seed
    assert seed.count("support_agent_case_") >= 5


def test_starter_prototype_declares_required_metadata_and_eval_cases() -> None:
    manifest = read("prototypes/support_agent/prototype.yaml")
    cases = read("prototypes/support_agent/evals/cases.yaml")

    assert "name: support_agent" in manifest
    assert "namespace: support.local.support_agent" in manifest
    assert "model_alias: support.fast" in manifest
    for connector in ("support-kb.search", "jira.create_ticket"):
        assert connector in manifest
    for case_name in ("happy_path", "retrieval", "missing_auth", "proposed_write", "structured_error"):
        assert f"name: {case_name}" in cases
