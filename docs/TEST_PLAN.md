# Test Plan and Traceability Matrix

All integration, gateway, SDK/CLI, browser, observability, chaos, and performance rows run
against the Compose services and `control_plane_test`; unit rows exercise the production
functions directly. A row is covered only when the named test or command exists and passes.

## SPEC traceability

| SPEC | Required behavior | Layer | Coverage |
| --- | --- | --- | --- |
| P0.1 | Layout, healthy Compose stack, FastAPI health, lint, CI | H | `tests/test_health.py`, `tests/test_compose_images.py`, `docker compose config --quiet`, Layer H Docker builds, `.github/workflows/ci.yml` |
| P1.1 | Tenant models, indexes, migrations, repeatable seed | B | `tests/test_models.py`, Layer B migration down/up/seed cycle |
| P1.2 | OIDC, session/org mapping, complete logout | B/F | `tests/test_auth.py`; Playwright `logout ends the application and Keycloak sessions` |
| P1.3 | Six roles and permission dependency on every route | A/B | `tests/test_permissions.py`, `tests/authz/test_scenarios.py` |
| P1.4 | Registry CRUD, versions, environments, prod promotion | B | `tests/test_registry.py` |
| P2.1 | Secret hashing, RS256 JWT, expiry/signature/org/JWKS/rotation | A/B | `tests/test_agent_identity.py`, `tests/unit/test_primitives.py` |
| P2.2 | Gateway validation, deny-by-default grant, forwarding | C | `tests/test_gateway.py`, `tests/gateway/test_failure_modes.py` |
| P2.3 | Four mock tools | C | `tests/test_mock_tools.py` |
| P3.1 | OPA decisions and fail-closed outage | C | `tests/test_opa_fail_closed.py`, `scripts/chaos_test.py` |
| P3.2 | All required Rego rules | A | `opa test policies -v` |
| P3.3 | Redacted hash-chain audit, immutable DB, verifier | A/D | `tests/test_audit.py`, `scripts/verify_audit.py` |
| P4.1 | Approve/reject/timeout/no-self-approval/notifier | B/F | `tests/test_approvals.py`; Playwright governance workflow and self-approval checks |
| P4.2 | Redis call/token/cost budgets and reason-bearing 429 | A/B | `tests/test_budgets.py` |
| P4.3 | Revocation checked on next call with latency | B/C/F | `tests/test_revocation.py`; Playwright governance workflow |
| P4.4 | Fernet credentials, gateway injection, no disclosure | A/C/D | `tests/test_secrets.py`, `tests/unit/test_primitives.py`, container log scan |
| P4.5 | PII/API-key redaction and 30+30 injection fixtures | A/D | `tests/test_guardrails.py`, `scripts/evaluate_guardrails.py` |
| P5.1 | 200+ authorization cases and Hypothesis properties | D | `tests/authz/test_scenarios.py` and `tests/authz/scenarios.yaml` |
| P5.2 | Required malicious-agent attacks, 100% blocked | D | `tests/attacks/test_attacks.py`, `python -m tests.attacks.run_attacks` |
| P5.3 | Three full-path k6 runs and dependency chaos | I | `tests/load/gateway.js`, `scripts/run_full_benchmark.py`, `scripts/chaos_test.py` |
| P5.4 | Lint/unit/Rego/authz/attack/audit/latency gates | I | `scripts/ci_security_gates.py`; Layer I gates the median of five p95 overheads at <35 ms |
| P6.1 | API/gateway metrics, traces, Grafana provisioning | G | `tests/test_observability.py`, `tests/observability/test_live_observability.py` |
| P6.2 | All dashboard governance views and workflows | F | `web/tests/dashboard.test.mjs`, `web/tests/e2e/governance.spec.ts` |
| P6.3 | SDK refresh/split URLs and every cpctl command live | E | `tests/test_sdk.py`, `tests/sdk/test_live_sdk_cli.py` |
| P7.1 | Dockerfiles, Fly validation, safe deploy config | H | `tests/test_deployment.py`, Docker builds, `fly.toml` static validation |
| P7.2 | Required README/DEMO content and valid links | H | `tests/test_documentation.py` |

## API and gateway routes

| Route | Coverage |
| --- | --- |
| `GET /health` (API and gateway) | `tests/test_health.py` |
| `GET /auth/login`, `GET /auth/callback`, `POST /auth/logout` | `tests/test_auth.py`, logout Playwright E2E |
| `GET /dashboard` | `tests/test_auth.py`, component and Playwright suites |
| `POST /token`, `GET /.well-known/jwks.json` | `tests/test_agent_identity.py`, gateway failure-mode suite |
| Agent create/read/version/credential/budget/promote routes | `tests/test_registry.py`, live SDK/CLI and Playwright suites |
| Tool create/read/version routes | `tests/test_registry.py`, Playwright governance workflow |
| `POST /grants`, `POST /agents/{id}/revoke` | `tests/test_governance_routes.py`, `tests/test_revocation.py`, live CLI/E2E |
| `POST /approvals/{id}/decision` | `tests/test_approvals.py`, Playwright governance workflow |
| `POST /audit/verify` | `tests/test_governance_routes.py`, live CLI/E2E |
| `POST /call` | gateway, mock-tool, attack, live SDK and Playwright suites |

For every non-public API route, `tests/test_permissions.py` fails if the route lacks an
authorization dependency. The role matrix and cross-tenant integration parametrization cover
all six roles and every tenant-addressable route.

## Dashboard page, controls, and states

| Page/control/state | Coverage |
| --- | --- |
| Dashboard page and signed-in user name/role | component source test; logout Playwright test |
| Refresh | governance Playwright workflow |
| Log out / signed-out page / Sign in | logout Playwright test |
| Register agent | component test; governance Playwright workflow |
| Register tool and risk selector | component test; governance Playwright workflow |
| Agent Kill switch | governance Playwright workflow |
| Create grant and agent/tool selectors | governance Playwright workflow |
| Governed destructive call | governance Playwright workflow |
| Approval Approve | second-user governance Playwright workflow |
| Approval Reject | component interaction suite and API integration approval test |
| Audit Verify chain | governance Playwright workflow |
| Agents, tools, grants, policies, approvals, access review, audit views | `web/tests/dashboard.test.mjs` and governance Playwright workflow |
| All zero-count/empty states | `web/tests/dashboard.test.mjs` component render fixture |
| API error banner and Retry | `web/tests/dashboard.test.mjs` component render fixture |
| Unauthenticated redirect/sign-in | logout Playwright test and unauthenticated Playwright test |
| Allowed, denied, destructive, self-approval, second-user approval | live Playwright governance tests |

## Execution layers

| Layer | Command selected by `scripts/run_all_tests.sh` |
| --- | --- |
| A Unit | primitive pytest, guardrail evaluator, `opa test` |
| B API integration | real Postgres/Redis/OPA API tests and permission/tenant matrices |
| C Gateway | real dependency gateway and mock-tool tests plus failure modes |
| D Security/attack | authz properties, attack runner, audit tamper, secret log scan |
| E SDK/CLI | live SDK token refresh and all cpctl commands |
| F Web | lint/build/component tests and live Playwright |
| G Observability | live metrics, dashboard JSON, emitted span checks |
| H Deployment/docs | image builds, deploy config, README/DEMO tests, sample-metric scan |
| I Performance | five full-path k6 runs at five concurrent users, median p95 overhead <35 ms, and chaos |
