# Agent Control Plane

Agent Control Plane is a deny-by-default governance gateway for AI agents. It gives every
agent a short-lived identity, checks tenant-scoped grants and Rego policy before every tool
call, enforces budgets and revocation in Redis, and writes each decision to a tamper-evident
audit chain. Operators get approval workflows, observability, a governance dashboard, and a
Python SDK/CLI in one local stack.

## Architecture

```mermaid
flowchart LR
    Human[Human operator] -->|OIDC| API[Control-plane API]
    Human --> Web[Next.js dashboard]
    Web --> API
    Agent[AI agent] -->|RS256 token + tool call| Gateway[Policy gateway]
    API --> DB[(PostgreSQL)]
    API --> Redis[(Redis)]
    Gateway --> DB
    Gateway --> Redis
    Gateway --> OPA[OPA / Rego]
    Gateway -->|allowed call| Tool[Registered tool]
    Gateway --> Audit[Hash-chained audit log]
    Audit --> DB
    API --> Telemetry[OpenTelemetry / Prometheus]
    Gateway --> Telemetry
    Telemetry --> Grafana[Grafana]
```

The API owns human authentication, registries, credentials, approvals, and revocation. The
gateway is the enforcement point: identity/revocation, grant, budget, policy, audit,
guardrail, and forwarding checks all remain on the call path. See the full [specification](docs/SPEC.md).

## Security scope

Agent JWTs are reusable short-lived bearer tokens. A captured valid bearer token can be replayed
until it expires or the agent is revoked; this is an accepted scope boundary, not a replay attack
the gateway currently detects. Ten-minute token lifetimes, TLS in deployment, and a fail-closed
Redis revocation check on every call limit exposure. A deployment requiring resistance to
pre-revocation token theft needs sender-constrained tokens or a proof-of-possession design.

## Measured results

These are measured values copied from [the benchmark record](docs/results.md), not projections.
The recorded confirmation used five concurrent k6 virtual users for ten seconds on an Apple M4;
OPA ran as native arm64 on Apple Silicon. The P5.4 gate requires the median of five runs’
p95 gateway overheads to be below 35 ms. The five-run calibration at five concurrent users
had a median of 29.418 ms, leaving 5.582 ms (19%) of headroom. The runner reports all five
measurements so slow runs remain visible. The synchronous ordered audit commit was the largest
measured cost and stays on the request path to durably record decisions in order.

| Metric | Measured value |
|---|---:|
| Completed gateway iterations | 497 |
| Direct p50 | 1.210 ms |
| Direct p95 | 1.760 ms |
| Gateway p50 | 11.690 ms |
| Gateway p95 | 19.190 ms |
| Gateway overhead p50 | 10.480 ms |
| Gateway overhead p95 | 17.430 ms |
| OPA-down fail-closed | true |
| Redis-down fail-closed | true |

The benchmark includes JWT validation, per-call Redis revocation checks, grant resolution,
budget charging, OPA evaluation, a committed audit insert, and forwarding to the same mock
tool used by the direct baseline. Reproduce it with the commands in [the results record](docs/results.md).

## Tradeoffs

- **Fail-closed vs. fail-open:** OPA or Redis loss denies calls, preserving the security
  boundary at the cost of agent availability. This is the right default for governed tools;
  deployments needing emergency continuity should design an explicit, audited break-glass path.
- **Short tokens vs. introspection:** ten-minute signed RS256 tokens avoid an introspection
  network hop and limit credential lifetime. Immediate revocation still needs Redis on every
  call, and key rotation must retain old public keys until issued tokens expire.
- **Sidecar vs. in-process:** a separate gateway centralizes enforcement across agent runtimes
  and keeps policy code out of tools. It adds a network hop and operational dependency; an
  in-process library would be faster but easier to bypass and harder to update consistently.

## Failure modes

- OPA or Redis unreachable: the gateway denies the call; operators inspect service health and
  restore the dependency before retrying.
- PostgreSQL unavailable or audit insertion fails: the request cannot complete safely because
  grants and the durable decision record are unavailable.
- Key mismatch or expired token: authentication fails; the SDK obtains a fresh token.
- Approval timeout or missing approver: destructive work remains paused and expires to denial.
- Tool timeout, malformed output, or prompt-injection signal: the gateway returns failure or
  blocks the output; the decision remains observable through metrics and audit data.
- Budget exhausted or agent revoked: the next call is rejected with no direct tool access.

## What I'd do differently

I would separate API and gateway deployment manifests from the start, use a managed key service
instead of a mounted PEM, and model migrations as backward-compatible expand/contract releases.
I would also add multi-region consistency tests for revocation and audit ordering, browser-driven
dashboard tests, and longer load runs before selecting production SLOs. The current measured run
is a development-host baseline, not a capacity claim.

## Quickstart

Prerequisites: Docker with Compose, Python 3.11 or newer, and a local virtual environment with
the project and `dev` extras installed.

```bash
python -m scripts.generate_dev_key
docker compose up --build --detach --wait
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.seed
.venv/bin/python -m pytest -q
```

The default stack contains only the core identity, policy, persistence, API, gateway, and web
services. Start optional operational or standalone test services with
`docker compose --profile observability --profile testing up --detach --wait`.

The generated signing key is a throwaway development credential with a `0755`
directory and `0644` file mode so non-root local containers can read it. Never use
this key in production.

Open the dashboard at `http://localhost:3000`, API health at `http://localhost:8000/health`,
and gateway health at `http://localhost:8001/health`. Grafana is available at
`http://localhost:3001` when the `observability` profile is running.
Follow [the demo script](docs/DEMO.md) for the governance story and [deployment guide](docs/DEPLOY.md)
for production configuration.

## Documentation

- [Demo script](docs/DEMO.md)
- [Deployment guide](docs/DEPLOY.md)
- [Measured results](docs/results.md)
- [Implementation progress](docs/PROGRESS.md)
- [Source specification](docs/SPEC.md)
