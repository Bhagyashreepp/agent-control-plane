# SPEC: every item needs implementation + tests + passing acceptance check

## P0 Setup
- P0.1 Monorepo layout, docker-compose (postgres, redis, opa, keycloak, api, gateway, web), FastAPI skeletons with /health, ruff, pre-commit, pytest, GitHub Actions (lint+test). AC: `docker compose up` healthy; CI workflow valid.

## P1 Data + Human auth
- P1.1 Models + Alembic migration: orgs, users, roles, user_roles, teams, agents, agent_versions, tools, tool_versions(risk_tier read|write|destructive|external), grants, policies, approvals, audit_log(prev_hash,hash), budgets. org_id everywhere, indexes, seed script. AC: migration up/down works; seed runs.
- P1.2 OIDC login via Keycloak, sessions, user->org mapping. AC: login flow test.
- P1.3 Roles org_admin, platform_engineer, agent_owner, approver, auditor, viewer; role->permission map; `require_permission` dependency on ALL routes. AC: per-role allow/deny matrix test passes.
- P1.4 Registry CRUD for agents and tools: versioning, env dev|staging|prod, promotion flow (prod needs approver). AC: tests incl. cross-tenant returns 404; viewer cannot create.

## P2 Agent identity + Gateway
- P2.1 Agent credentials (client_id/secret hashed). POST /token issues RS256 JWT (10 min) with agent_id, org_id, env, scopes. /.well-known/jwks.json, key rotation. AC: tests for expiry, bad signature, wrong org, rotation.
- P2.2 Gateway POST /call {tool,args}: validate JWT via JWKS, resolve tool, require grant (deny-by-default), forward, return result. AC: granted=200, no grant=403.
- P2.3 Mock tools: github.read_issue, sql.query, email.send, sql.drop_table(destructive). AC: each callable through gateway.

## P3 Policy + Audit
- P3.1 OPA integration: input {agent,tool,args,env,time,call_count} -> allow|deny|require_approval. Fail closed if OPA unreachable. AC: test with OPA stopped returns deny.
- P3.2 Rego policies: env match, hourly call cap, read-only SQL only, destructive->require_approval, risk-tier rules, data classification ceiling. `opa test` unit tests. AC: `opa test` passes.
- P3.3 Append-only hash-chained audit log for every decision (agent,tool,redacted args,decision,policy version,ts). DB trigger blocks UPDATE/DELETE. scripts/verify_audit.py. AC: tampering test makes verify fail.

## P4 Governance
- P4.1 Approvals: require_approval pauses call, creates approval, timeout->deny, approve/reject API (approver only, no self-approval), Slack webhook notifier (env-configured, mockable). AC: approve, reject, timeout tests.
- P4.2 Redis budgets/rate limits per agent (calls, tokens, cost) -> 429 with reason. AC: tests.
- P4.3 Kill switch: POST /agents/{id}/revoke, Redis revocation checked every call, measure revoke->block latency in test. AC: blocked on next call; latency recorded.
- P4.4 Secrets: tool credentials encrypted (Fernet), injected by gateway, never in agent-visible responses. AC: test asserts no secret in any response/log.
- P4.5 Guardrails: PII redaction (email, phone, SSN, API keys) on logs+tool inputs; prompt-injection scanner on tool outputs (block/flag). 30 positive + 30 negative fixtures, print precision/recall. AC: metrics printed and saved.

## P5 Testing/security
- P5.1 /tests/authz/scenarios.yaml with 200+ allow/deny cases (role x action, agent x tool x env, cross-tenant) + runner; Hypothesis properties: no self-escalation, no cross-tenant access. AC: zero false-allows.
- P5.2 /tests/attacks malicious agents: privilege escalation, expired token, confused deputy, injection via tool output, cross-tenant, OPA-down. Bearer-token replay before token expiry or agent revocation is an accepted scope boundary; short token lifetimes and per-call revocation limit exposure, but a captured valid bearer token is not replay-detected. Results table with % blocked; nonzero exit if any succeeds. AC: 100% blocked.
- P5.3 k6 load script (p50/p95 gateway overhead vs direct), chaos script (stop OPA, then Redis; assert fail-closed). Results to docs/results.md. AC: results file populated with measured numbers.
- P5.4 CI gates: lint, unit, rego, authz suite, attack suite, audit verify, latency budget (median of five runs’ p95 gateway overheads <35 ms at five concurrent k6 users, calibrated on Apple Silicon, with all five measurements reported). AC: introduce a deliberate permission bug on a branch, CI-equivalent local run fails; revert.

## P6 Observability + UI + SDK
- P6.1 OpenTelemetry traces (api+gateway), Prometheus metrics (calls, denials, approval latency, cost/agent), Grafana dashboard provisioned. AC: metrics endpoint serves; dashboard JSON provisioned.
- P6.2 Next.js dashboard: agents, tools, grants, policies, live audit log with verify button, approval queue, kill switch, access review (unused grants). AC: builds; component/e2e smoke tests pass.
- P6.3 Python SDK Client.call_tool() with token fetch/refresh + CLI cpctl (agent create, grant add, revoke, audit verify). AC: tests with mocked server.

## P7 Deploy + Docs
- P7.1 Dockerfiles, deploy config (fly.toml or Terraform), HTTPS, env secrets, migrations on release, seeded public demo tenant with nightly reset + rate limits. AC: config validates locally; deploy steps documented in docs/DEPLOY.md.
- P7.2 README: pitch, Mermaid architecture, results table from docs/results.md (measured only), tradeoffs (fail-closed vs open, short tokens vs introspection, sidecar vs in-process), failure modes, what I'd do differently, quickstart. Plus docs/DEMO.md demo script.
