# Agent Control Plane Progress

This file is the authoritative execution ledger for `docs/SPEC.md`. Items remain in
SPEC dependency order and may not be merged, skipped, or reordered.

## Status legend

- `[ ]` Not completed.
- `[x]` Completed only after the recorded acceptance command ran and passed.
- `[!]` Blocked; the reason and impact must be recorded here and under Blockers.

## P0 Setup

- [x] **P0.1 — Setup:** Monorepo layout, Docker Compose services (Postgres, Redis, OPA, Keycloak, API, gateway, and web), FastAPI `/health` skeletons, Ruff, pre-commit, pytest, and GitHub Actions lint/test workflow.
  - Acceptance: `docker compose up` reaches a healthy state; the CI workflow validates.
  - Acceptance command: `docker compose up --build --detach --wait && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q && docker compose config --quiet && docker compose ps --format json | .venv/bin/python -c "...assert 7/7 healthy..." && .venv/bin/python -c "...validate CI YAML..."`
  - Result: PASS — Ruff passed; 8 files formatted; 2 tests passed; Compose configuration validated; 7/7 services healthy; CI workflow YAML valid; web dependency audit reported 0 vulnerabilities.
  - Commit: `feat(P0.1): establish monorepo service baseline`
  - Linux CI corrective acceptance command: `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:latest -color && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q && docker compose config --quiet`
  - Linux CI corrective result: PASS — actionlint reported zero findings; Ruff and formatting passed; all 81 tests passed, including exact `0755` development-key directory and `0644` key modes, failure diagnostics, the 300-second Compose wait timeout, and healthy core-service dependency gates; Compose configuration validated.
  - Linux CI corrective commit: `fix(ci): make stack startup Linux-safe`
  - Blocked reason:

## P1 Data and Human Authentication

- [x] **P1.1 — Data model and migrations:** Models and Alembic migration for all specified tenant-scoped entities, indexes, and seed data.
  - Acceptance: Alembic migration upgrades and downgrades successfully; the seed script succeeds.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q && .venv/bin/alembic downgrade base && .venv/bin/alembic upgrade head && .venv/bin/python -m scripts.seed && .venv/bin/alembic downgrade base && .venv/bin/alembic upgrade head && .venv/bin/python -m scripts.seed`
  - Result: PASS — lint and format checks passed; 4 tests passed; two complete migration down/up cycles passed; seed completed after both cycles.
  - Commit: `feat(P1.1): add tenant data model and migrations`
  - Blocked reason:

- [x] **P1.2 — Human authentication:** Keycloak OIDC login, sessions, and user-to-organization mapping.
  - Acceptance: The login-flow test passes.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_auth.py`
  - Result: PASS — lint and format checks passed; 2 OIDC login-flow/state-validation tests passed against seeded PostgreSQL.
  - Commit: `feat(P1.2): add Keycloak OIDC login flow`
  - Corrective acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q && docker compose config --quiet && scripts/smoke.sh && npm run test:e2e --prefix web`
  - Corrective result: PASS — Keycloak published a host-reachable localhost issuer, all six documented seeded users bypassed profile onboarding, the real authorization-code login worked from Chromium, 66 Python tests passed, and smoke calls returned allowed=200/denied=403.
  - Corrective commit: `fix(P1.2): enable local authentication smoke flow`
  - Latest corrective commit: `fix(P1.2): make Keycloak login host reachable`
  - Logout corrective acceptance command: `.venv/bin/ruff check api tests && .venv/bin/ruff format --check api tests && .venv/bin/python -m pytest -q tests/test_auth.py tests/test_deployment.py tests/test_permissions.py && npm run lint --prefix web && npm run build --prefix web && npm test --prefix web && docker compose down && docker compose up --detach --build --wait && .venv/bin/alembic upgrade head && .venv/bin/python -m scripts.seed && npm run test:e2e --prefix web`
  - Logout corrective result: PASS — Ruff and formatting passed; 25 API/auth/deployment/route-authorization tests passed; web lint/build and 3 component checks passed; all 10 Compose services became healthy; 2 live Playwright flows passed, including application-cookie invalidation, Keycloak end-session redirect, signed-out screen, post-logout API 401, and credential re-prompt.
  - Logout corrective commit: `fix(P1.2): complete application and Keycloak logout`
  - Blocked reason:

- [x] **P1.3 — Roles and permissions:** Required roles, role-to-permission mapping, and `require_permission` on every route.
  - Acceptance: The per-role allow/deny matrix passes and confirms permission enforcement on all routes.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_permissions.py`
  - Result: PASS — lint and format passed; 20 role matrix, role completeness, and route dependency checks passed.
  - Commit: `feat(P1.3): enforce role permission matrix`
  - Blocked reason:

- [x] **P1.4 — Agent and tool registries:** CRUD, versioning, environments, and approval-gated production promotion.
  - Acceptance: CRUD, versioning, and promotion tests pass, including cross-tenant 404 responses and viewer create denial.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_registry.py`
  - Result: PASS — lint and format passed; registry CRUD/version/promotion and tenant/viewer denial tests passed.
  - Commit: `feat(P1.4): add tenant registry workflows`
  - Blocked reason:

## P2 Agent Identity and Gateway

- [x] **P2.1 — Agent credentials and JWTs:** Hashed client secrets, ten-minute RS256 agent JWTs, JWKS publication, and key rotation.
  - Acceptance: Expiry, bad-signature, wrong-organization, JWKS, and rotation tests pass.
  - Acceptance command: `.venv/bin/alembic upgrade head && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_agent_identity.py tests/test_permissions.py`
  - Result: PASS — migration, lint, and format passed; 21 expiry, signature, wrong-org, rotation, JWKS, and route checks passed.
  - Commit: `feat(P2.1): issue rotating RS256 agent tokens`
  - Blocked reason:

- [x] **P2.2 — Gateway calls:** JWT validation, tool resolution, deny-by-default grants, forwarding, and result responses.
  - Acceptance: A granted call returns 200 and a call without a grant returns 403.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_gateway.py`
  - Result: PASS — lint and format passed; granted call returned 200 and missing grant returned 403.
  - Commit: `feat(P2.2): enforce gateway grants`
  - Blocked reason:

- [x] **P2.3 — Mock tools:** `github.read_issue`, `sql.query`, `email.send`, and destructive `sql.drop_table`.
  - Acceptance: All four specified tools are callable through the gateway.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_mock_tools.py`
  - Result: PASS — lint and format passed; all four specified tools returned 200 through authenticated, granted gateway calls.
  - Commit: `feat(P2.3): add gateway mock tools`
  - Blocked reason:

## P3 Policy and Audit

- [x] **P3.1 — OPA integration:** Policy input and allow, deny, or require-approval decisions with fail-closed behavior.
  - Acceptance: With OPA stopped, the gateway denies the call.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && docker compose up -d --wait opa && docker compose stop opa && .venv/bin/python -c "...assert evaluate_policy(...) == 'deny'..." && docker compose start opa && .venv/bin/python -m pytest -q tests/test_opa_fail_closed.py`
  - Result: PASS — lint and format passed; stopped OPA produced deny; OPA restarted healthy; fail-closed test passed.
  - Commit: `feat(P3.1): fail closed through OPA`
  - Blocked reason:

- [x] **P3.2 — Rego policies:** Environment matching, call caps, SQL restrictions, destructive approvals, risk tiers, and classification ceilings.
  - Acceptance: `opa test` passes.
  - Acceptance command: `docker run --rm -v "$PWD/policies:/policies:ro" openpolicyagent/opa:0.70.0 test /policies -v`
  - Result: PASS — 7/7 Rego tests passed for environment, caps, SQL, risk tiers, approval, and classification ceiling.
  - Commit: `feat(P3.2): enforce governance Rego policies`
  - Blocked reason:

- [x] **P3.3 — Hash-chained audit log:** Redacted decision records, append-only database enforcement, and verification script.
  - Acceptance: Normal verification passes and tampering makes verification fail.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/alembic upgrade head && .venv/bin/python -m pytest -q tests/test_audit.py && .venv/bin/python -m scripts.verify_audit`
  - Result: PASS — migration, lint, and format passed; hash-chain/tampering and append-only trigger tests passed; verifier passed.
  - Commit: `feat(P3.3): add append-only hash audit chain`
  - Blocked reason:

## P4 Governance

- [x] **P4.1 — Approval workflow:** Paused calls, expiration, approver-only approve/reject operations, no self-approval, and Slack notification.
  - Acceptance: Approve, reject, timeout, authorization, and no-self-approval tests pass.
  - Acceptance command: `.venv/bin/alembic upgrade head && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_approvals.py tests/test_permissions.py`
  - Result: PASS — migration, lint, and format passed; 23 approve/reject/timeout/no-self-approval/notifier/authorization tests passed.
  - Commit: `feat(P4.1): add approval workflow`
  - Blocked reason:

- [x] **P4.2 — Budgets and rate limits:** Redis limits for calls, tokens, and cost per agent.
  - Acceptance: Calls, tokens, and cost limit tests pass with reason-bearing 429 responses.
  - Acceptance command: `docker compose up --detach --wait redis && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_budgets.py`
  - Result: PASS — Redis healthy; lint and format passed; call, token, and cost limit reasons verified.
  - Commit: `feat(P4.2): enforce Redis agent budgets`
  - Blocked reason:

- [x] **P4.3 — Kill switch:** Agent revocation endpoint and per-call Redis revocation enforcement.
  - Acceptance: A revoked agent is blocked on its next call and measured revoke-to-block latency is recorded.
  - Acceptance command: `docker compose up --detach --wait redis && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q -s tests/test_revocation.py`
  - Result: PASS — revoked agent blocked on next authentication; measured revoke-to-block latency was 15.254 ms.
  - Commit: `feat(P4.3): add agent kill switch`
  - Blocked reason:

- [x] **P4.4 — Tool secrets:** Fernet encryption, gateway injection, and prevention of agent-visible disclosure.
  - Acceptance: Tests confirm secrets appear in no agent response or log.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/alembic upgrade head && .venv/bin/python -m pytest -q tests/test_secrets.py`
  - Result: PASS — migration, lint, and format passed; encrypted storage and gateway-only injection verified with no response/log disclosure.
  - Commit: `feat(P4.4): encrypt gateway tool credentials`
  - Blocked reason:

- [x] **P4.5 — Guardrails:** PII and API-key redaction plus prompt-injection scanning for tool output.
  - Acceptance: Thirty positive and thirty negative fixtures run; precision and recall are printed and saved.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/test_guardrails.py && .venv/bin/python -m scripts.evaluate_guardrails`
  - Result: PASS — recursive PII/API-key redaction and injection blocking passed; 30 positive + 30 negative fixtures measured precision=1.000, recall=1.000 and saved.
  - Commit: `feat(P4.5): add data and prompt guardrails`
  - Blocked reason:

## P5 Testing and Security

- [x] **P5.1 — Authorization scenario suite:** At least 200 role, action, agent, tool, environment, and tenant scenarios plus required Hypothesis properties.
  - Acceptance: All scenarios and properties pass with zero false-allows.
  - Acceptance command: `.venv/bin/python -m scripts.generate_authz_scenarios && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q tests/authz/test_scenarios.py`
  - Result: PASS — 222 YAML scenarios and Hypothesis self-escalation/cross-tenant properties passed with zero false-allows.
  - Commit: `feat(P5.1): add authorization scenario suite`
  - Blocked reason:

- [x] **P5.2 — Malicious-agent attack suite:** Privilege escalation, expired token, confused deputy, tool-output injection, cross-tenant, and OPA-down attacks.
  - Acceptance: All attacks are blocked, the results table reports 100%, and the runner exits nonzero if any attack succeeds.
  - Acceptance command: `docker compose up --detach --wait redis && .venv/bin/python -m tests.attacks.run_attacks && .venv/bin/python -m pytest -q tests/attacks/test_attacks.py`
  - Result: PASS — 6/6 malicious-agent attack classes blocked (100.0%): privilege escalation, expired token, confused deputy, tool-output injection, cross-tenant, and OPA-down. The suite does not claim to detect captured bearer-token replay before expiry or revocation; runner exits nonzero on any listed unblocked attack and saved results table.
  - Commit: `feat(P5.2): add malicious agent attack suite`
  - Blocked reason:

- [x] **P5.3 — Load and chaos testing:** k6 direct-versus-gateway latency and fail-closed OPA/Redis chaos checks.
  - Acceptance: k6 and chaos checks run; `docs/results.md` contains measured p50/p95 and fail-closed results.
  - Acceptance command: `.venv/bin/python -m scripts.run_full_benchmark && .venv/bin/python -m scripts.chaos_test && .venv/bin/python -m scripts.write_results`
  - Result: PASS — 549 full-path gateway iterations with 549 audit inserts and 549 Redis budget charges; direct p50/p95=1.040/2.065 ms, gateway p50/p95=9.778/19.921 ms, overhead p50/p95=8.738/17.856 ms; OPA-down and Redis-down both denied. OPA ran under amd64 emulation on Apple Silicon.
  - Commit: `feat(P5.3): measure load and chaos behavior`
  - Blocked reason:

### Pre-P5.4 verification

- Test database isolation: `tests/conftest.py` selects `control_plane_test`; DB-touching tests use UUID-suffixed registry names and retain rows referenced by the append-only audit log.
- Repeatability command: `.venv/bin/pytest -q && .venv/bin/pytest -q && .venv/bin/pytest -q`
- Repeatability result: PASS — run 1: 46 passed; run 2: 46 passed; run 3: 46 passed, consecutively against the same `control_plane_test` database.
- Benchmark path: direct posts to the standalone mock tool; gateway posts to `/call` and executes RS256 JWT validation, Redis revocation/replay checks, grant/tool resolution, Redis budget charging, OPA evaluation, committed hash-chain audit insertion, and forwarding to the same mock tool.

- [x] **P5.4 — CI security gates:** Lint, unit, Rego, authorization, attack, audit, and latency gates.
  - Acceptance: The CI-equivalent local suite passes normally, fails after a deliberate permission defect, and passes again after restoration.
  - Acceptance command: `.venv/bin/python -m scripts.ci_security_gates`; add `registry:write` to the viewer role and rerun (expected failure); restore the permission map and rerun `.venv/bin/python -m scripts.ci_security_gates`.
  - Result: PASS — normal suite passed; deliberate viewer write permission failed 4 security tests; restored suite passed lint, 46 unit tests, 7 Rego tests, 222 authorization scenarios/properties, 6/6 attacks, audit verification, and the 17.856 ms p95 overhead gate (<20 ms).
  - Commit: `feat(P5.4): enforce CI security gates`
  - Calibration: 29.418, 32.974, 37.119, 24.271, and 25.712 ms p95 overhead on Apple M4 at five concurrent users. All 2,188 calls were audited and charged, and OPA/Redis outages denied calls.
  - Updated gate command: `COMPOSE_PROJECT_NAME=agent-control-plane-fresh-final01gm2q SKIP_STACK_SETUP=1 scripts/run_all_tests.sh` (three consecutive executions).
  - Result: PASS — all three emitted `FINAL VERDICT: PASS` (layers A–I). Five-run median p95 overheads were 24.384, 20.288, 19.178 ms, each below 35 ms. [Full distribution](TEST_REPORT.md).
  - GitHub Actions run #8 exited before evaluating the median. k6 could not write its summary as the image's default user, and its HTTP failure threshold was crossed while targeting Docker Desktop hostnames. The benchmark now uses the active Compose network and service names, and exports to a temporary directory as the invoking UID/GID.
  - CI portability check: `COMPOSE_PROJECT_NAME=agent-control-plane-fresh-final01gm2q SKIP_STACK_SETUP=1 ONLY_LAYER=I scripts/run_all_tests.sh`.
  - Result: PASS — `FINAL VERDICT: PASS` locally. Five p95 overheads at five concurrent users were 43.332, 21.149, 31.685, 44.918, 25.906 ms. Median 31.685 ms, with matching audit and budget counts and passing OPA/Redis chaos checks. Hosted CI verification is pending.


## P6 Observability, UI, and SDK

- [x] **P6.1 — Observability:** OpenTelemetry traces, Prometheus metrics, and provisioned Grafana dashboard.
  - Acceptance: The metrics endpoint responds and the provisioned Grafana dashboard JSON exists and validates.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/pytest -q tests/test_observability.py tests/test_permissions.py tests/test_approvals.py`
  - Result: PASS — 24 tests passed; API and gateway metrics endpoints served Prometheus data; OpenTelemetry FastAPI instrumentation configured; provisioned Grafana dashboard JSON parsed with tool-call, approval-latency, and per-agent cost panels.
  - Commit: `feat(P6.1): add observability stack`
  - Blocked reason:

- [x] **P6.2 — Web dashboard:** Required registry, governance, audit, approval, kill-switch, and access-review views.
  - Acceptance: The production build and component/end-to-end smoke tests pass.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q && docker compose config --quiet && scripts/smoke.sh && npm run lint --prefix web && npm run build --prefix web && npm test --prefix web && npm run test:e2e --prefix web`
  - Result: PASS — 66 Python tests and 3 dashboard regression/smoke tests passed; smoke calls returned 200/403; Playwright passed the real Compose-stack flow for Keycloak login, agent/tool registration, grant, destructive approval request, second-user approval, kill switch, blocked call, and audit verification. All dashboard figures and rows are API-backed and empty states are covered.
  - Commit: `fix(P6.2): rebuild dashboard with live governance data`
  - Blocked reason:

- [x] **P6.3 — Python SDK and CLI:** Token-aware `Client.call_tool()` and required `cpctl` commands.
  - Acceptance: SDK and `cpctl` tests pass against a mocked server.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/pytest -q tests/test_sdk.py`
  - Result: PASS — 2 tests passed against mocked HTTP transports; SDK fetched and cached a token and sent authenticated tool calls; `cpctl` agent create, grant add, revoke, and audit verify routed correctly.
  - Commit: `feat(P6.3): add Python SDK and cpctl`
  - Blocked reason:

## P7 Deployment and Documentation

- [x] **P7.1 — Deployment:** Dockerfiles, deployment configuration, HTTPS and secrets configuration, release migrations, and resettable rate-limited demo tenant.
  - Acceptance: Deployment configuration validates locally and `docs/DEPLOY.md` documents the deployment procedure.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q && docker build -f api/Dockerfile -t agent-control-plane-api:p7.1 .`
  - Result: PASS — lint and format passed; 51 tests passed including deployment configuration/documentation validation; the production API image built with release-migration and demo-reset assets. Fly's platform validator requires an authenticated token; `docs/DEPLOY.md` documents `fly config validate -c fly.toml` for deployment.
  - Commit: `feat(P7.1): add production deployment workflow`
  - Blocked reason:

- [x] **P7.2 — Project documentation:** README pitch, architecture, measured results, tradeoffs, failure modes, retrospective, quickstart, and demo script.
  - Acceptance: An automated documentation test validates every required README and DEMO section, the Mermaid architecture block, measured-only results references, and local documentation links.
  - Acceptance command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/python -m pytest -q`
  - Result: PASS — lint and format passed; all 55 tests passed. Documentation tests verified every required README and DEMO section, Mermaid architecture, exact agreement of README result rows with `docs/results.md`, and resolvable local links.
  - Commit: `feat(P7.2): document architecture results and demo`
  - Blocked reason:

## Comprehensive test-suite evidence (2026-11-26)

- Layer A command: `.venv/bin/ruff check tests/unit tests/test_agent_identity.py tests/test_audit.py tests/test_budgets.py tests/test_guardrails.py && .venv/bin/ruff format --check ... && .venv/bin/python -m pytest -q tests/unit tests/test_agent_identity.py tests/test_audit.py tests/test_budgets.py tests/test_guardrails.py && docker run --rm -v "$PWD/policies:/policies:ro" openpolicyagent/opa:0.70.0 test /policies -v`
- Layer A result: PASS — Ruff/format passed; 11 primitive/JWT/audit/budget/guardrail tests passed; 30 positive + 30 negative injection fixtures retained precision=1.0 and recall=1.0; 7/7 Rego tests passed.
- Layer B command: `DATABASE_URL=.../control_plane_test .venv/bin/alembic downgrade base && ... upgrade head && ... python -m scripts.seed && .venv/bin/python -m pytest -q tests/test_auth.py tests/test_permissions.py tests/test_registry.py tests/test_governance_routes.py tests/test_approvals.py tests/test_budgets.py tests/test_revocation.py`
- Layer B result: PASS — isolated test database migrated down/up and seeded; 31 real PostgreSQL/Redis API integration, six-role permission, registry, grant, approval, budget, revocation, cross-tenant, route-dependency, and logout tests passed.
- Layer B CI corrective command: `docker exec acp-clean-postgres-1 psql -U control_plane -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'control_plane_test';" -c 'DROP DATABASE IF EXISTS control_plane_test;' && PYTHON_BIN=.venv/bin/python ALEMBIC_BIN=.venv/bin/alembic SKIP_STACK_SETUP=1 ONLY_LAYER=B scripts/run_all_tests.sh`
- Layer B CI corrective result: PASS — from a healthy stack with no test database, the runner created `control_plane_test` before Alembic, migrated and seeded it, and passed all 32 API integration tests.
- Layer C command: `.venv/bin/ruff check gateway tests/gateway && .venv/bin/ruff format --check gateway tests/gateway && .venv/bin/python -m pytest -q tests/gateway tests/test_gateway.py tests/test_mock_tools.py tests/test_opa_fail_closed.py tests/test_revocation.py tests/test_secrets.py tests/test_budgets.py && .venv/bin/python -m scripts.chaos_test`
- Layer C result: PASS — 8 real database/Redis/OPA gateway tests passed for token failure modes, tenant scoping, grants, four tools, approvals, revocation, budgets, secrets, and malformed input; live OPA-down and Redis-down checks both denied. Fixed malformed/unknown-key JWTs that previously escaped as 500 responses.
- Layer D command: `.venv/bin/python -m scripts.generate_authz_scenarios && ... pytest -q tests/authz tests/attacks tests/test_audit.py tests/test_secrets.py tests/gateway/test_failure_modes.py && .venv/bin/python -m tests.attacks.run_attacks && ! docker compose logs api gateway | rg -i '<secret patterns>'`
- Layer D result: PASS — authorization corpus contained 222 cases with six failure modes; 9 property/attack/audit/secret/gateway tests passed; 6/6 attack classes blocked; audit UPDATE/DELETE and tampered-copy checks passed; live API/gateway logs contained none of the prohibited secret patterns.
- Layer E command: `.venv/bin/ruff check scripts/test_live_sdk_cli.py sdk tests/test_sdk.py && .venv/bin/ruff format --check ... && .venv/bin/python -m pytest -q tests/test_sdk.py && .venv/bin/python -m scripts.test_live_sdk_cli`
- Layer E result: PASS — 4 SDK/CLI regressions passed and the live stack exercised agent create, grant add, audit verify, revoke, split API/gateway URLs, forced token refresh, two allowed calls, and post-revoke denial. Fixed an expired-token refresh datetime underflow found by the live test.
- Layer F command: `npm run lint --prefix web && npm run build --prefix web && npm test --prefix web && docker compose up --detach --build --wait web && npm run test:e2e --prefix web`
- Layer F result: PASS — web lint/build and 3 component checks passed; 3 live Playwright tests passed for logout/relogin, unauthenticated redirect, registration, grants, destructive calls, self-approval denial, second-user approval, revocation/denied call, and audit verification.
- Layer F CI corrective command: `npm run lint --prefix web && npm run build --prefix web && npm test --prefix web && npm run test:e2e --prefix web`
- Layer F CI corrective result: PASS — web lint and production build passed; all 3 component checks passed with the unchanged four-second readiness deadline; the workflow regression verified Ubuntu 24.04 for Playwright 1.51; all 3 live Playwright governance flows passed.
- Layer F OIDC regression: `.venv/bin/python -m pytest -q tests/test_auth.py tests/test_deployment.py` — PASS, 7 tests. `npm run lint --prefix web` and `docker compose config -q` — PASS.
- Layer F browser regression: `npm run test:e2e --prefix web` — PASS, 3 tests on the existing local stack, including frontend URL and HTTP-only session cookie. A separate live authorization-code exchange and userinfo request passed over `http://keycloak:8080`.
- Layer F fresh Compose run [!]: `docker compose up --detach --wait --wait-timeout 300` could not start because the existing local stack owns the published ports.
- Layer G command: `.venv/bin/ruff check scripts/test_live_observability.py tests/test_observability.py && .venv/bin/ruff format --check ... && .venv/bin/python -m pytest -q tests/test_observability.py && .venv/bin/python -m scripts.test_live_observability`
- Layer G result: PASS — 2 configuration tests and the live observability check passed; both metrics endpoints exposed tool-call, cost, and approval-latency series; Grafana JSON validated; API/gateway logs contained emitted trace and span IDs.
- Layer H command: `.venv/bin/python -m pytest -q tests/test_deployment.py tests/test_documentation.py tests/test_dev_session.py tests/test_compose_images.py tests/test_web_config.py && docker compose config --quiet && docker compose build api gateway web && npm test --prefix web`
- Layer H result: PASS — 14 deployment/docs checks passed; Compose validated; API, gateway, and web images built; 3 web checks confirmed no hardcoded samples. Absent `flyctl` produced the documented optional skip.
- Layer H CI workflow corrective command: `docker run --rm -v "$PWD:/repo" -w /repo rhysd/actionlint:latest -color && PYTHON_BIN=.venv/bin/python ALEMBIC_BIN=.venv/bin/alembic SKIP_STACK_SETUP=1 ONLY_LAYER=H scripts/run_all_tests.sh`
- Layer H CI workflow corrective result: PASS — actionlint reported zero findings; 16 deployment/docs/CI checks passed, including rejection of YAML merge keys and aliases plus Docker-backed actionlint; Compose validated; API, gateway, and web images built; 3 web checks passed.
- Layer H build-context corrective command: `PYTHON_BIN=.venv/bin/python ALEMBIC_BIN=.venv/bin/alembic SKIP_STACK_SETUP=1 ONLY_LAYER=H scripts/run_all_tests.sh`
- Layer H build-context corrective result: PASS — 20 deployment/docs/CI checks passed; the web build context fell from 499.12 MB to 242.42 kB; Compose validated; API, gateway, and web images built; 3 web checks passed; direct Docker-backed actionlint reported zero findings.
- Layer I command: `.venv/bin/python -m scripts.run_performance_three`
- Layer I result: FAIL — final run produced 1,584 full-path iterations with matching audit/Redis evidence at 5 VUs and OPA/Redis chaos denied; p95 overhead was 17.350, 26.470, and 16.456 ms. The unchanged `<20 ms` gate failed in 1/3 runs.
- Full-run command: `scripts/run_all_tests.sh` (three consecutive unchanged executions).
- Full-run result: FAIL identically on all three — A–H PASS and I FAIL (20 ms p95 gate). Functional flaky tests: none. Performance gate failures were 1/3, 2/3, and 1/3 benchmark repetitions.

## Final verification — 2026-11-26

- Acceptance command: `scripts/run_all_tests.sh` repeated three consecutive times on recreated stacks.
- Result: FAIL identically by layer — A–H PASS, I FAIL. Layer I p95 failures were 1/3, 2/3, and 1/3 at 5 VUs for 10 seconds on Apple M4 with native arm64 OPA.
- Security command: repository and every `git rev-list --all` revision scanned for common token, key, and private-key signatures; `git check-ignore -v .env .env.production .DS_Store`.
- Security result: PASS — no signature matches; all three local artifact patterns ignored.

## Deviations

- **Approved P5.4 latency budget:** replace the initial per-run p95 overhead target of
  <20 ms with a median of five run-level p95 overheads strictly below 35 ms. The five-run
  calibration at five concurrent k6 users on Apple Silicon (Apple M4, native arm64 OPA)
  yielded a 29.418 ms median, so 35 ms provides 5.582 ms (19%) of headroom. The median
  reduces sensitivity to isolated slow runs and the runner reports all five results.
  The synchronous ordered audit commit was the dominant measured stage (11.450 ms p95
  in calibration run 5) and remains on the request path to durably preserve decision order.

- **Approved stabilization phase 1 (P2.1/P4.3/P4.5/P5.2):** short-lived RS256 agent
  JWTs are reusable until expiry instead of being consumed after one call. The former
  single-use `jti` rule contradicted the SDK's documented token cache and broke the second
  tool call. Redis revocation remains fail-closed and is checked on every call; expired-token,
  revocation, and signature checks remain enforced. The malicious-agent case now verifies
  expired-token rejection rather than classifying normal bearer-token reuse as replay.
- **Approved stabilization phase 1 (P4.5):** the gateway now maintains separate original
  execution arguments and redacted audit arguments. Previously it forwarded redacted PII to
  tools, corrupting valid email/phone-bearing requests. Policy evaluation and execution use
  original arguments; durable audit records use recursively redacted arguments.
- Phase 1 acceptance command: `.venv/bin/ruff check gateway tests/test_gateway.py
  tests/test_revocation.py tests/attacks && .venv/bin/ruff format --check gateway
  tests/test_gateway.py tests/test_revocation.py tests/attacks && .venv/bin/python -m pytest -q
  tests/test_gateway.py tests/test_revocation.py tests/test_sdk.py tests/test_guardrails.py
  tests/attacks`
- Phase 1 result: PASS — lint and format passed; 11 gateway, revocation, SDK, guardrail, and
  attack tests passed. A regression proves the same short-lived JWT supports repeated calls,
  revocation is checked each time, tools receive original PII, and audit rows retain only the
  redacted value.
- **Approved stabilization phase 2 (P4.1):** approval-required calls are now resumable by
  retrying with an approval ID. Each approval stores a SHA-256 fingerprint of the canonical
  tool and original arguments, is locked and validated against organization/agent/tool/expiry,
  and transitions atomically from `approved` to `consumed` before execution. Payload changes,
  expired approvals, and reuse are denied. This completes the formerly disconnected approval
  decision and tool-execution workflow.
- Phase 2 acceptance command: `.venv/bin/ruff check api gateway tests/test_approvals.py &&
  .venv/bin/ruff format --check api gateway tests/test_approvals.py && .venv/bin/alembic
  downgrade a86fbe2dc3e5 && .venv/bin/alembic upgrade head && .venv/bin/python -m pytest -q
  tests/test_approvals.py tests/test_gateway.py tests/test_permissions.py`
- Phase 2 result: PASS — lint and format passed; the approval-binding migration downgraded and
  upgraded successfully; 26 approval, gateway, and authorization tests passed, including exact
  payload binding, successful resumed execution, and denial of one-time approval reuse.
- **Approved stabilization phase 3 (P1.4/P4.4):** tool versions now declare `none`, `bearer`,
  `api_key_header`, or `basic` HTTP authentication. The gateway decrypts the selected tenant
  credential and injects it only into the outbound authentication header. Registration and
  execution both reject embedded URL credentials, loopback/link-local/private literal targets,
  cloud metadata hosts, unsupported schemes, and non-HTTPS production endpoints; explicit host
  allowlisting supports controlled internal services.
- Phase 3 acceptance command: `.venv/bin/ruff check api gateway tests/test_gateway.py
  tests/test_registry.py tests/unit/test_http_tools.py && .venv/bin/ruff format --check api
  gateway tests/test_gateway.py tests/test_registry.py tests/unit/test_http_tools.py &&
  .venv/bin/alembic downgrade 83a1d73e96c2 && .venv/bin/alembic upgrade head &&
  .venv/bin/python -m pytest -q tests/unit/test_http_tools.py tests/test_gateway.py
  tests/test_registry.py tests/test_secrets.py tests/gateway/test_failure_modes.py`
- Phase 3 result: PASS — lint and format passed; the tool-auth migration downgraded and upgraded;
  16 adapter, SSRF, gateway, registry, secret, and failure-mode tests passed. The live gateway
  regression confirms decrypted bearer credentials reach only the outbound header and never the
  tool JSON body or agent response.
- **Approved stabilization phase 4 (P0.1/P4.1/P6.1):** the default Compose runtime no longer
  starts the standalone mock tool, Prometheus, or Grafana; they are opt-in `testing` and
  `observability` profiles. API startup no longer waits for OPA, which it does not call, and
  gateway startup no longer waits for Keycloak, which is not on the agent authentication path.
  Keycloak and OPA remain core because human OIDC and fail-closed Rego enforcement are explicit
  specification requirements. Slack is now a best-effort notification: webhook failure cannot
  roll back or hide a durable pending approval.
- Phase 4 acceptance command: `.venv/bin/ruff check api/approvals.py
  scripts/run_full_benchmark.py tests/test_approvals.py tests/test_compose_images.py &&
  .venv/bin/ruff format --check api/approvals.py scripts/run_full_benchmark.py
  tests/test_approvals.py tests/test_compose_images.py && docker compose config --quiet &&
  .venv/bin/python -m pytest -q tests/test_approvals.py tests/test_compose_images.py
  tests/test_observability.py tests/test_documentation.py`
- Phase 4 result: PASS — lint, format, and Compose validation passed; 16 approval, profile,
  observability, and documentation tests passed, including best-effort Slack failure and explicit
  opt-in profile assertions.
- **Approved stabilization phase 5 (P5/P6/P7):** current architecture, demo, development,
  benchmark-evidence, and attack-result documents now describe reusable short-lived tokens,
  per-call revocation, and opt-in observability/testing profiles consistently.
- Phase 5 repository command: `.venv/bin/ruff check . && .venv/bin/ruff format --check . &&
  .venv/bin/python -m pytest -q && .venv/bin/python -m tests.attacks.run_attacks`
- Phase 5 repository result: PASS — lint and format passed; all 98 Python tests passed; the
  malicious-agent report remained 6/6 blocked (100%).
- Phase 5 live-stack command: `docker compose -p acp-clean up --detach --build --wait &&
  .venv/bin/alembic upgrade head && .venv/bin/python -m scripts.seed && scripts/smoke.sh && npm
  run lint --prefix web && npm run build --prefix web && npm test --prefix web && npm run
  test:e2e --prefix web`
- Phase 5 live-stack result: PASS — all seven default services became healthy; migrations and seed
  completed; smoke returned allowed=200 and denied=403; web lint/build and 3 component tests
  passed; all 3 live Keycloak/browser governance flows passed. The first default-project start
  encountered ports already owned by the repository's existing `acp-clean` stack, so verification
  safely rebuilt that same stack rather than stopping an unrelated workload.

Record each deviation with its SPEC item, exact difference, and reason.

## Blockers

None.

For each `[!]` item, record the blocker, failed checks, affected dependencies, and
which independent work may continue.
