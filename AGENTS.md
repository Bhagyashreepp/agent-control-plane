# Agent Control Plane
Governance platform: register agents/tools, RBAC+ABAC, enforce on every tool call via gateway.
Stack: FastAPI, Postgres, SQLAlchemy+Alembic, Redis, OPA(Rego), Keycloak(OIDC), Next.js+Tailwind, Docker Compose, pytest, Hypothesis, k6, OpenTelemetry, Prometheus, Grafana, GitHub Actions.
Layout: /api /gateway /policies /web /sdk /tests /infra /docs /scripts

## Hard rules
- docs/SPEC.md is the source of truth. Implement every item exactly. Never skip, merge, defer, or stub an item.
- No TODOs, placeholders, fake/mocked-away logic, or `pass` bodies in non-test code.
- docs/PROGRESS.md is the state file. Read it first every session. Update it after every item.
- An item is [x] only when its acceptance checks ran and passed. Paste the command + result line in PROGRESS.md.
- If blocked, mark [!] with the reason, continue with independent items, and list blockers at the end. Never silently drop work.
- Security: deny-by-default, fail-closed, org_id on every table, RS256 short-lived agent JWTs, hash-chained audit log, never log secrets.
- Commit after each item: `feat(<item-id>): <summary>`.
- Keep outputs short: don't print file contents; summarize in <=5 lines per item.
- Deviations from SPEC require writing the reason under "Deviations" in PROGRESS.md.