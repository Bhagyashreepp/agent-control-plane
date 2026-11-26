# Deployment

## Prerequisites

Provision PostgreSQL, Redis, OPA, Keycloak, and a Fly.io application. Configure DNS for the
application hostname; `fly.toml` redirects HTTP to platform-terminated HTTPS.

## Secrets

Set `DATABASE_URL`, `REDIS_URL`, `OPA_URL`, `OIDC_ISSUER`, `OIDC_CLIENT_ID`,
`OIDC_CLIENT_SECRET`, `SESSION_SECRET`, `FERNET_KEY`, and `AGENT_JWT_KEY_PATH` with
`fly secrets set`. Mount the RS256 private key as a secret file. Never put values in source,
images, or `fly.toml`.

## Release

From the repository root, run `fly config validate -c fly.toml`, then `fly deploy -c fly.toml`.
The release command runs `alembic upgrade head` before traffic moves. Confirm `/health` and
`/metrics`, OPA policy availability, Redis, and the Grafana dashboards before enabling agents.

## Public demo reset

Install `infra/demo-reset.cron` in the scheduler container. It runs
`python -m scripts.reset_demo` nightly at 03:00 UTC. The reset preserves the append-only audit
chain, restores the read-only demo grant, clears revocation and hourly counters, and restores
limits of 100 calls, 10,000 tokens, and 10 cost units per hour. The scheduler must receive the
same `DATABASE_URL` and `REDIS_URL` secrets as the application.

## Rollback

Deploy the preceding image. Database migrations must be backward compatible; run an Alembic
downgrade only during a maintenance window after verifying no newer records depend on it.
