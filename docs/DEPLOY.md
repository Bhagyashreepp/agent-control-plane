# Deployment

Docker Compose is the primary supported deployment. Hosting is intentionally undecided; no host
below is recommended. Production uses `docker-compose.prod.yml`, not the local development file.

## Secrets

All hosts need PostgreSQL, Redis, OPA, and Keycloak. Required variables are `DATABASE_URL`,
`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `REDIS_URL`, `REDIS_PASSWORD`,
`KEYCLOAK_URL`, `KEYCLOAK_PUBLIC_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_DATABASE_URL`,
`KC_BOOTSTRAP_ADMIN_USERNAME`, `KC_BOOTSTRAP_ADMIN_PASSWORD`, `OIDC_CLIENT_ID`,
`OIDC_CLIENT_SECRET`, `OIDC_CALLBACK_URL`, `POST_LOGIN_URL`, `POST_LOGOUT_URL`,
`SESSION_SECRET`, `CORS_ORIGINS`, `FERNET_KEY`, and `AGENT_JWT_KEY_FILE`. Redirects and CORS
must use selected HTTPS origins. Production fixes `COOKIE_SECURE=true` and has no secret defaults.

## Release

Run `docker compose -f docker-compose.prod.yml run --rm api alembic upgrade head` before traffic.
Estimated minimum footprint is 4 shared vCPU, 8 GiB RAM, and 30 GiB persistent disk: API and
gateway 512 MiB each, web/OPA/Redis about 256 MiB each, Keycloak 1.5 GiB, and PostgreSQL 2 GiB.
These are planning estimates, not measured capacity limits.

## Generic container hosting

Build the three Dockerfiles, preserve their non-root users and health checks, provision the four
required services, mount the JWT PEM at `/run/secrets/agent_jwt_key`, and expose only HTTPS ingress.
Run the migration command as a release job. Estimate: 4 vCPU, 8 GiB, 30 GiB disk.

## Fly.io

Use separate apps for API, gateway, web, OPA, and Keycloak with managed PostgreSQL and Redis.
Keep dependency traffic private and store variables as secrets. `fly.toml` covers the API and
migration release command. Static local validation is mandatory; `fly config validate -c fly.toml`
(or `flyctl config validate -c fly.toml`) is optional and clearly skipped when absent. Estimate: five shared machines totaling
about 4 vCPU/4 GiB plus data services.

## Railway

Create services from the three Dockerfiles plus OPA and Keycloak, attach PostgreSQL and Redis,
use private dependency URLs, mount the JWT PEM, and run migrations as an API pre-deploy command.
Estimate: 4 vCPU/6–8 GiB plus 30 GiB database storage.

## Render

Create API, gateway, web, OPA, and Keycloak services with managed PostgreSQL/Redis. Use environment
groups and a secret JWT file, private networking, and an API migration pre-deploy command.
Estimate: three 512 MiB apps, OPA 512 MiB, Keycloak 2 GiB, plus data services.

## VPS with Docker Compose and Caddy

Use at least 4 vCPU, 8 GiB RAM, and 40 GiB SSD. Store secrets in a root-readable untracked file,
start `docker-compose.prod.yml`, run migrations, and publish only Caddy ports 80/443. Proxy HTTPS
to web, API, and Keycloak; never publish PostgreSQL, Redis, OPA, or gateway. Back up data volumes.

## Public demo reset

Install `infra/demo-reset.cron` in the scheduler container. It runs
`python -m scripts.reset_demo` nightly at 03:00 UTC. The reset preserves the append-only audit
chain, restores the read-only demo grant, clears revocation and hourly counters, and restores
limits of 100 calls, 10,000 tokens, and 10 cost units per hour. The scheduler must receive the
same `DATABASE_URL` and `REDIS_URL` secrets as the application.

## Rollback

Deploy the preceding image. Database migrations must be backward compatible; run an Alembic
downgrade only during a maintenance window after verifying no newer records depend on it.
