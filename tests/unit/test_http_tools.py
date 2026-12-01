import pytest

from gateway.http_tools import tool_request_auth, validate_tool_endpoint


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://localhost/admin",
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data",
        "http://metadata.google.internal/computeMetadata/v1",
        "ftp://example.com/file",
        "https://user:password@example.com/tool",
    ],
)
def test_ssrf_and_credential_bearing_endpoints_are_rejected(endpoint: str) -> None:
    with pytest.raises(ValueError):
        validate_tool_endpoint(endpoint)


def test_supported_http_auth_modes_build_headers_without_exposing_other_secrets() -> None:
    credentials = {"TOKEN": "bearer-secret", "KEY": "api-secret", "unused": "hidden"}
    headers, auth = tool_request_auth(
        auth_type="bearer",
        credential_name="TOKEN",
        auth_header=None,
        credentials=credentials,
    )
    assert headers == {"Authorization": "Bearer bearer-secret"}
    assert auth is None
    headers, auth = tool_request_auth(
        auth_type="api_key_header",
        credential_name="KEY",
        auth_header="X-API-Key",
        credentials=credentials,
    )
    assert headers == {"X-API-Key": "api-secret"}
    assert auth is None
