import httpx

from apps.cli.health import (
    HealthState,
    classify_compose_service,
    combine_cli_and_http_state,
    parse_compose_ps,
    parse_supabase_status,
    probe_http,
)


def test_parse_compose_ps_accepts_json_array() -> None:
    payload = '[{"Service":"api","State":"running","Health":"healthy"}]'
    services = parse_compose_ps(payload)
    assert services["api"]["State"] == "running"
    assert services["api"]["Health"] == "healthy"


def test_parse_compose_ps_accepts_newline_json_objects() -> None:
    payload = '{"Service":"api","State":"running"}\n{"Service":"streamlit","State":"exited"}\n'
    services = parse_compose_ps(payload)
    assert set(services) == {"api", "streamlit"}


def test_classify_compose_service_states() -> None:
    assert classify_compose_service({"State": "running", "Health": "healthy"}) == HealthState.HEALTHY
    assert classify_compose_service({"State": "running", "Health": "starting"}) == HealthState.STARTING
    assert classify_compose_service({"State": "running"}) == HealthState.STARTING
    assert classify_compose_service({"State": "exited"}) == HealthState.UNAVAILABLE


def test_parse_supabase_status_detects_running_services() -> None:
    output = "API URL: http://127.0.0.1:54321\nStudio URL: http://127.0.0.1:54323\n"
    status = parse_supabase_status(output)
    assert status["api_url"] == "http://127.0.0.1:54321"
    assert status["studio_url"] == "http://127.0.0.1:54323"


def test_http_probe_result_augments_cli_state() -> None:
    assert combine_cli_and_http_state(HealthState.HEALTHY, True) == HealthState.HEALTHY
    assert combine_cli_and_http_state(HealthState.HEALTHY, False) == HealthState.DEGRADED
    assert combine_cli_and_http_state(HealthState.STARTING, False) == HealthState.STARTING
    assert combine_cli_and_http_state(HealthState.UNAVAILABLE, True) == HealthState.UNAVAILABLE


def test_probe_http_returns_false_for_connection_errors(monkeypatch) -> None:
    def raise_error(*args, **kwargs):
        raise httpx.ConnectError("no service")

    monkeypatch.setattr(httpx, "get", raise_error)

    assert probe_http("http://127.0.0.1:1") is False
