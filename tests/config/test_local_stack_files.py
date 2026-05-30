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
