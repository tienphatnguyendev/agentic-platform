from platform_sdk.errors import SECRET_KEYS, PlatformError


def test_secret_key_markers_are_exposed() -> None:
    assert SECRET_KEYS == ("secret", "key", "token", "password", "credential")


def test_platform_error_serializes_redacted_details() -> None:
    error = PlatformError(
        error_code="CONFIGURATION_ERROR",
        message="Missing model route",
        component="platform_sdk",
        retryable=False,
        prototype_namespace="support.local.support_agent",
        prototype_run_id="run_123",
        trace_id="trace_123",
        audit_event_id="audit_123",
        details={"secret": "sk-live-secret", "field": "model_alias"},
    )

    body = error.to_dict()

    assert body == {
        "error": {
            "error_code": "CONFIGURATION_ERROR",
            "message": "Missing model route",
            "component": "platform_sdk",
            "retryable": False,
            "prototype_namespace": "support.local.support_agent",
            "prototype_run_id": "run_123",
            "trace_id": "trace_123",
            "audit_event_id": "audit_123",
            "details": {"secret": "[REDACTED]", "field": "model_alias"},
        }
    }
