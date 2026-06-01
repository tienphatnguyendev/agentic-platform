from pathlib import Path

from apps.cli.env import SecretStatus, classify_value, load_env_file, public_env_summary


def test_load_env_file_reads_simple_key_values(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# local file\n"
        "AGENTIC_ENVIRONMENT=dev\n"
        "OPENAI_API_KEY=\n"
        "LITELLM_MASTER_KEY=sk-local-dev\n"
        'QUOTED="hello world"\n'
    )

    values = load_env_file(env_file)

    assert values["AGENTIC_ENVIRONMENT"] == "dev"
    assert values["OPENAI_API_KEY"] == ""
    assert values["LITELLM_MASTER_KEY"] == "sk-local-dev"
    assert values["QUOTED"] == "hello world"


def test_classify_value_reports_missing_sample_set_and_remote_url() -> None:
    assert classify_value("OPENAI_API_KEY", "") == SecretStatus.MISSING
    assert classify_value("OPENAI_API_KEY", "   ") == SecretStatus.MISSING
    assert classify_value("LITELLM_MASTER_KEY", "change-me") == SecretStatus.SAMPLE
    assert classify_value("SUPABASE_URL", "http://localhost:54321") == SecretStatus.SET
    assert classify_value("SUPABASE_URL", "https://example.supabase.co") == SecretStatus.NON_LOCAL_LOOKING
    assert classify_value("MLFLOW_TRACKING_URI", "http://localhost:5000") == SecretStatus.SET
    assert classify_value("MLFLOW_TRACKING_URI", "https://mlflow.example.com") == SecretStatus.NON_LOCAL_LOOKING


def test_public_env_summary_never_includes_raw_secret_values() -> None:
    summary = public_env_summary(
        {
            "OPENAI_API_KEY": "sk-live-secret",
            "SUPABASE_SERVICE_ROLE_KEY": "service-secret",
            "SUPABASE_URL": "https://example.supabase.co",
            "AGENTIC_ENVIRONMENT": "dev",
        }
    )

    assert summary["OPENAI_API_KEY"] == "set"
    assert summary["SUPABASE_SERVICE_ROLE_KEY"] == "set"
    assert summary["SUPABASE_URL"] == "non-local-looking"
    assert summary["AGENTIC_ENVIRONMENT"] == "set"
    assert "sk-live-secret" not in repr(summary)
    assert "service-secret" not in repr(summary)


def test_env_example_includes_local_runtime_knobs() -> None:
    env_example = Path(".env.example").read_text()

    assert "PLATFORM_STORE_BACKEND=" in env_example
    assert "GATEWAY_MODEL_MODE=" in env_example
    assert "POLICY_VERSION=" in env_example
