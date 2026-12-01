import ipaddress
import os
from urllib.parse import urlparse

import httpx


def _allowlisted_hosts() -> set[str]:
    configured = os.getenv("TOOL_ENDPOINT_HOST_ALLOWLIST", "")
    allowed = {host.strip().lower() for host in configured.split(",") if host.strip()}
    if os.getenv("ENV", "local") in {"local", "test"}:
        allowed.update({"mock-tool", "tool"})
    return allowed


def validate_tool_endpoint(endpoint: str) -> None:
    if endpoint.startswith("mock://"):
        return
    parsed = urlparse(endpoint)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("tool endpoint must be mock:// or an absolute HTTP(S) URL")
    if parsed.username or parsed.password:
        raise ValueError("tool endpoint must not contain embedded credentials")
    host = parsed.hostname.lower()
    if os.getenv("ENV", "local") not in {"local", "test"} and parsed.scheme != "https":
        raise ValueError("production tool endpoints must use HTTPS")
    if host in _allowlisted_hosts():
        return
    if host == "localhost" or host.endswith(".localhost") or host == "metadata.google.internal":
        raise ValueError("tool endpoint host is not allowed")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return
    if any(
        (
            address.is_private,
            address.is_loopback,
            address.is_link_local,
            address.is_multicast,
            address.is_reserved,
            address.is_unspecified,
        )
    ):
        raise ValueError("tool endpoint address is not allowed")


def tool_request_auth(
    *,
    auth_type: str,
    credential_name: str | None,
    auth_header: str | None,
    credentials: dict[str, str],
) -> tuple[dict[str, str], httpx.BasicAuth | None]:
    if auth_type == "none":
        return {}, None
    if auth_type == "basic":
        try:
            return {}, httpx.BasicAuth(credentials["username"], credentials["password"])
        except KeyError as exc:
            raise ValueError("basic authentication requires username and password secrets") from exc
    if not credential_name or credential_name not in credentials:
        raise ValueError("configured tool credential is unavailable")
    if auth_type == "bearer":
        return {"Authorization": f"Bearer {credentials[credential_name]}"}, None
    if auth_type == "api_key_header" and auth_header:
        return {auth_header: credentials[credential_name]}, None
    raise ValueError("invalid tool authentication configuration")
