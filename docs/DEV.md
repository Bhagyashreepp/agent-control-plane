# Development Smoke Check

`scripts/smoke.sh` creates a unique development agent, provisions its short-lived
credential and budget, grants the registered `github.read_issue` tool with `cpctl`,
and makes one gateway call through the Python SDK. It prints `HTTP_STATUS=200` when
the complete path is available.

## Prerequisites

Start the stack, apply migrations, and seed it:

```bash
docker compose up --detach --build --wait
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.seed
```

Keycloak is available to the host at `http://localhost:8080`. Open
`http://localhost:8000/auth/login` to sign in; the callback returns to the dashboard at
`http://localhost:3000`. The browser always uses the published host URL.

Keycloak advertises the host-reachable `http://localhost:8080` issuer. The API reaches
that same issuer through Docker's `host.docker.internal` address, preventing issuer
mismatches during the authorization-code exchange.

The dashboard proxies authenticated API and gateway requests server-side, so the
host browser can use the same signed session cookie without cross-origin fetches.

The local realm seeds one user for each application role:

| Role | Username | Password |
| --- | --- | --- |
| org_admin | `admin` | `local-admin` |
| platform_engineer | `platform-engineer` | `local-platform-engineer` |
| agent_owner | `agent-owner` | `local-agent-owner` |
| approver | `approver` | `local-approver` |
| auditor | `auditor` | `local-auditor` |
| viewer | `viewer` | `local-viewer` |

These credentials and the local session secret are development-only. They are absent
from the deploy configuration.

## Logout and switch users

Use **Log out** in the dashboard header. Logout clears the control-plane session cookie,
ends the Keycloak SSO session, and returns to the dashboard's signed-out screen. Protected
dashboard/API requests then return `401 authentication required`.

To switch between seeded users, log out first, select **Sign in with Keycloak** on the
signed-out screen, and enter the other username and password from the table above. Because
the Keycloak session was ended, the login form prompts for credentials instead of silently
reusing the previous user.

`scripts/smoke.sh` creates a local org-admin session automatically when
`CONTROL_PLANE_SESSION` is unset. To generate one directly, run:

```bash
ENV=local SESSION_SECRET=local-development-session-key-change-me \
  .venv/bin/python -m scripts.dev_session
```

The helper refuses to run unless `ENV=local`. The smoke script does not print its
generated session cookie or agent secret.

## Run it

```bash
scripts/smoke.sh
```

Optional endpoint and executable overrides are available through
`CONTROL_PLANE_URL`, `CONTROL_PLANE_GATEWAY_URL`, `PYTHON_BIN`, and `CPCTL_BIN`.
By default, the script invokes the cpctl main function with the project Python, so an
editable package installation is not required.

## Fail-closed checks

Run the same script before, during, and after each dependency outage. Every run uses a
new agent, so revocation, replay, and budget state from an earlier run do not interfere.

```bash
scripts/smoke.sh                         # expect ALLOWED=200, DENIED=403
docker compose stop opa
scripts/smoke.sh                         # record fail-closed statuses
docker compose start opa
docker compose stop redis
scripts/smoke.sh                         # record fail-closed statuses
docker compose start redis
docker compose up --detach --wait
scripts/smoke.sh                         # expect ALLOWED=200, DENIED=403 again
```

The script reports the gateway response rather than requiring status 200, so it remains
usable while OPA or Redis is deliberately unavailable. Agent creation and grant setup
still require the API and PostgreSQL to be reachable.

### Verified local output

The sequence above was run on 2026-11-25. The response bodies identified the specific
fail-closed path; the status lines were:

```text
# dependencies available
ALLOWED_HTTP_STATUS=200
DENIED_HTTP_STATUS=403

# OPA stopped
ALLOWED_HTTP_STATUS=403
DENIED_HTTP_STATUS=403

# Redis stopped
ALLOWED_HTTP_STATUS=401
DENIED_HTTP_STATUS=401
```

OPA-down returned `policy denied`. Redis-down returned `agent revoked`, the gateway's
fail-closed authentication response when revocation state cannot be checked. The normal
denied call returned `grant required`.
