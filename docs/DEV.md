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

Export the value of an authenticated org-admin `session` cookie. Pass only the cookie
value, not the `session=` prefix:

```bash
export CONTROL_PLANE_SESSION='<signed-session-cookie>'
```

The script intentionally does not print the session cookie or generated agent secret.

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
scripts/smoke.sh                         # expect HTTP_STATUS=200
docker compose stop opa
scripts/smoke.sh                         # expect a non-200 policy denial
docker compose start opa
docker compose stop redis
scripts/smoke.sh                         # expect a non-200 fail-closed denial
docker compose start redis
docker compose up --detach --wait
scripts/smoke.sh                         # expect HTTP_STATUS=200 again
```

The script reports the gateway response rather than requiring status 200, so it remains
usable while OPA or Redis is deliberately unavailable. Agent creation and grant setup
still require the API and PostgreSQL to be reachable.
