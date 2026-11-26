from datetime import UTC, datetime, timedelta

import httpx


class Client:
    def __init__(
        self,
        base_url: str,
        client_id: str,
        client_secret: str,
        *,
        gateway_url: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self.http = httpx.Client(base_url=base_url.rstrip("/"), transport=transport, timeout=10)
        self.gateway = (
            self.http
            if gateway_url is None
            else httpx.Client(base_url=gateway_url.rstrip("/"), transport=transport, timeout=10)
        )
        self._token: str | None = None
        self._expires_at = datetime.min.replace(tzinfo=UTC)

    def token(self) -> str:
        if self._token and datetime.now(UTC) < self._expires_at - timedelta(seconds=30):
            return self._token
        response = self.http.post(
            "/token", json={"client_id": self.client_id, "client_secret": self.client_secret}
        )
        response.raise_for_status()
        body = response.json()
        self._token = body["access_token"]
        self._expires_at = datetime.now(UTC) + timedelta(seconds=int(body["expires_in"]))
        return self._token

    def call_tool(self, tool: str, args: dict[str, object]) -> dict[str, object]:
        response = self.gateway.post(
            "/call",
            json={"tool": tool, "args": args},
            headers={"Authorization": f"Bearer {self.token()}"},
        )
        response.raise_for_status()
        return response.json()

    def close(self) -> None:
        if self.gateway is not self.http:
            self.gateway.close()
        self.http.close()

    def __enter__(self):
        return self

    def __exit__(self, *_args) -> None:
        self.close()
