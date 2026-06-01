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


def test_platform_error_redacts_nested_details() -> None:
    error = PlatformError(
        error_code="CONFIGURATION_ERROR",
        message="Missing model route",
        component="platform_sdk",
        details={
            "headers": {
                "Authorization": "Bearer live-token",
                "Cookie": "session=abc",
                "field": "model_alias",
            },
            "items": [
                {"api-key": "sk-live-secret"},
                {"note": "failed with sk-live-secret"},
            ],
        },
    )

    assert error.to_dict()["error"]["details"] == {
        "headers": {
            "Authorization": "[REDACTED]",
            "Cookie": "[REDACTED]",
            "field": "model_alias",
        },
        "items": [
            {"api-key": "[REDACTED]"},
            {"note": "failed with [REDACTED]"},
        ],
    }


def test_platform_error_redacts_secret_bearing_message_and_detail_strings() -> None:
    error = PlatformError(
        error_code="CONFIGURATION_ERROR",
        message="Provider rejected sk-live-secret with Bearer abc123",
        component="platform_sdk",
        details={
            "reason": "Basic abc123",
            "normal": "Missing model route",
        },
    )

    body = error.to_dict()

    assert error.message == "Provider rejected [REDACTED] with Bearer [REDACTED]"
    assert body["error"]["message"] == "Provider rejected [REDACTED] with Bearer [REDACTED]"
    assert body["error"]["details"] == {
        "reason": "Basic [REDACTED]",
        "normal": "Missing model route",
    }
