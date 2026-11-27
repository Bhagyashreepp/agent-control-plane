# Independent Verification — 2026-11-26

## Final release verification

Three consecutive `scripts/run_all_tests.sh` executions on recreated Compose stacks produced the
same verdict: layers A–H PASS and layer I FAIL. At 5 VUs for 10 seconds per repetition, overhead
p95 was 17.544/17.925/24.697 ms, 23.116/17.870/20.502 ms, and
17.350/26.470/16.456 ms. The fixed `<20 ms` gate failed 1/3, 2/3, and 1/3 times. Apple M4,
native arm64 OPA. No threshold was changed.

Layer H passed locally; absent `flyctl` printed `SKIP: flyctl is absent; static Fly validation
passed`. Repository and full-history scans found no token/key/private-key signatures. `.env`,
`.env.*`, and `.DS_Store` are ignored. No push or deployment occurred.

Scope: committed work P0.1 through P6.3. Existing `PROGRESS.md` evidence was not
treated as proof. No GitHub push was performed and no new SPEC item was started.

## Baseline and clean environment

- Baseline branch: `main`, initially clean, 26 commits ahead of `origin/main`.
- No uncommitted or untracked P7.1 files existed to list or preserve. P7.1 and P7.2
  were already committed (`5af6df3`, `72c85ae`).
- `docker compose down -v` succeeded. The first clean build failed because the
  gateway image omitted the packaged `sdk` directory. After `dcc9d63`, a fresh
  build completed and all 10 services became healthy.
- `alembic upgrade head` applied all five revisions and `python -m scripts.seed`
  printed `seed complete`.
- Final status: api, gateway, Grafana, Keycloak, mock-tool, OPA, PostgreSQL,
  Prometheus, Redis, and web are all running; every configured health check is healthy.

## Static and repeatability checks

| Check | Fresh result |
|---|---|
| `ruff check .` | PASS — `All checks passed!` |
| `ruff format --check .` | PASS — 79 files formatted |
| `opa test /policies -v` | PASS — 7/7 |
| `npm --prefix web run lint` | PASS after fixing removed `next lint` command |
| `npm --prefix web run build` | PASS — production build and four routes generated |
| Full pytest run 1 | PASS — 57/57 against `control_plane_test` |
| Full pytest run 2 | PASS — 57/57 against `control_plane_test` |
| Full pytest run 3 | PASS — 57/57 against `control_plane_test` |
| Final suite after fixes | PASS — 63/63 |

No flaky failure occurred. All pytest invocations emitted the same Starlette warning:
legacy `httpx` TestClient integration is deprecated in favor of `httpx2`.

## P0.1–P6.3 acceptance audit

| Item | Command run now | Result |
|---|---|---|
| P0.1 | `docker compose up -d --build --wait`; Ruff; Compose status | PASS after `dcc9d63`; initial clean build failed |
| P1.1 | two `alembic downgrade base` / `upgrade head` / seed cycles | PASS |
| P1.2 | `pytest -rA tests/test_auth.py` | PASS 2/2 |
| P1.3 | `pytest -rA tests/test_permissions.py` | PASS 20/20, later 20/20 with new routes |
| P1.4 | `pytest -rA tests/test_registry.py` | PASS 2/2 |
| P2.1 | `pytest -rA tests/test_agent_identity.py` | PASS 1/1 (expiry, signature, org, JWKS, rotation assertions) |
| P2.2 | `pytest -rA tests/test_gateway.py` | PASS 1/1 (200 granted, 403 no grant) |
| P2.3 | `pytest -rA tests/test_mock_tools.py` | PASS 1/1 (all four tools) |
| P3.1 | `pytest -rA tests/test_opa_fail_closed.py`; live chaos | PASS; OPA-down denied |
| P3.2 | `opa test /policies -v` | PASS 7/7 |
| P3.3 | `pytest -rA tests/test_audit.py`; `python -m scripts.verify_audit` | PASS 2/2; verifier passed |
| P4.1 | `pytest -rA tests/test_approvals.py`; live self-approval | PASS 3/3; live 403 |
| P4.2 | `pytest -rA tests/test_budgets.py` | PASS; call/token/cost reasons asserted |
| P4.3 | `pytest -s tests/test_revocation.py`; live cpctl revoke | PASS, 11.873 ms; live path passed after `175dfcd` |
| P4.4 | `pytest -rA tests/test_secrets.py`; container-log grep | PASS; grep returned no matches |
| P4.5 | `pytest -rA tests/test_guardrails.py`; evaluator | PASS; precision 1.000, recall 1.000 |
| P5.1 | generator; `pytest -rA tests/authz/test_scenarios.py` | PASS; 216 scenarios and both properties |
| P5.2 | attack runner; attack pytest | PASS; 6/6 blocked (100%) |
| P5.3 | full benchmark; chaos; results writer | PASS functional measurement; 479/479 full paths, OPA/Redis deny |
| P5.4 | `python -m scripts.ci_security_gates` | **FAIL** — latency p95 34.754 ms >= 20 ms; preceding gates passed |
| P6.1 | observability pytest; live metrics/Grafana/log spans | PASS after `5792457`; both metrics 200, Grafana 200, trace IDs emitted |
| P6.2 | ESLint, production build, `npm test` | PASS after `352bff1`; 2/2 web tests |
| P6.3 | SDK/cpctl tests plus live transcript below | PASS after `d1e3e07` and `91f74e0` |

The deliberate P5.4 permission mutation was not repeated because the normal gate already
fails its latency criterion. Mutating permissions cannot establish a passing normal baseline.

## Security verification

- Missing token: gateway authentication returns 401 `bearer token required` (covered by
  authentication path inspection; no permissive fallback exists).
- Expired token, bad signature, wrong organization: fresh P2.1 assertions all passed.
- Revoked agent: live token request after cpctl revoke returned 403 `agent unavailable`.
- No grant: live SDK call returned 403 `grant required`.
- OPA stopped and Redis stopped: live chaos output was
  `{"opa_down_denied": true, "redis_down_denied": true}`; both services were restarted healthy.
- Destructive call: live result was `require_approval` with an approval ID. Live self-approval
  returned 403 `self-approval is forbidden`; timeout denial passed in `tests/test_approvals.py`.
- Budget exhaustion: fresh budget tests passed for calls, tokens, and cost and asserted the
  exact reason strings used by reason-bearing 429 gateway responses.
- Audit: verifier printed `audit verification passed`; UPDATE/DELETE trigger checks passed;
  the in-memory tampered copy failed `verify_rows` as required.
- Secret scan: `rg 'verification-secret|agent-secret|local-development-only|Bearer ey|api[_-]?key'`
  over API and gateway container logs returned no matches. Secret response/log regression passed.
- Cross-tenant: registry foreign reads returned 404 and the new grant route foreign-ID test
  returned 404. Authorization properties reported no cross-tenant access.

## Live SDK/cpctl transcript

The smoke used an authenticated local session cookie; secret and cookie values are omitted.

```text
cpctl agent create verification-agent
=> {"id":"c6de...43d0","name":"verification-agent","org_id":"0000...0001"}
cpctl grant add c6de...43d0 85d9...aafd
=> {"id":"52bb...f074","status":"created"}
SDK call verification.read
=> 200 {"result":{"number":7,"title":"Mock issue","state":"open"}}
SDK call verification.denied
=> 403 {"detail":"grant required"}
SDK call verification.destroy
=> {"decision":"require_approval","approval_id":"35fa...b25b"}
self approval
=> 403 {"detail":"self-approval is forbidden"}
cpctl revoke c6de...43d0
=> {"status":"revoked"}
SDK call after revoke
=> 403 {"detail":"agent unavailable"}
```

The approval API's approve-by-a-second-user path passed in the item test, but the live smoke
stopped after demonstrating the required self-approval rejection and did not execute a second
human's live approval cookie.

## Observability and benchmark

- API `/metrics`: 200 with Prometheus exposition data.
- Gateway `/metrics`: 200 with Prometheus exposition data.
- Grafana `/api/health`: 200; provisioned dashboard JSON test passed.
- Exported gateway spans contained concrete `trace_id` and `span_id` values after the fix.
- k6: 5 VUs for 10 seconds, 479 completed full-path iterations, 0 failed requests.
- Direct p50/p95: 1.505/3.715 ms. Gateway p50/p95: 13.182/38.468 ms.
- Gateway overhead p50/p95: 11.677/34.754 ms.
- `docs/results.md`, `docs/k6-summary.json`, and `docs/benchmark_evidence.json` were regenerated
  from this run and agree with it. README measured rows were synchronized.

## Defects fixed

| Commit | Defect |
|---|---|
| `dcc9d63 fix(P0.1)` | Gateway/mock image could not build after SDK became a packaged module |
| `352bff1 fix(P6.2)` | Next.js 16 removed `next lint`; replaced with supported ESLint CLI |
| `d1e3e07 fix(P6.3)` | cpctl grant/audit routes were absent and live session auth was unavailable |
| `5792457 fix(P6.1)` | Instrumentation existed but Compose exported no spans |
| `5fb18f4 fix(P5.3)` | Fresh benchmark artifacts and README measurements were stale |
| `91f74e0 fix(P6.3)` | SDK could not address separate API and gateway services |
| `175dfcd fix(P4.3)` | API container revocation used unreachable localhost Redis |

## Discrepancies and remaining failures

- `PROGRESS.md` says P0.1 clean Compose build and P6.2 lint pass; both failed before fixes above.
- `PROGRESS.md` says P6.3 works, but only mocked transport had been tested; live grant/audit,
  split endpoints, and CLI authentication were broken before fixes.
- `PROGRESS.md` says traces are present, but no exporter was enabled before the fix.
- `PROGRESS.md` records P5.3/P5.4 overhead p95 17.856 ms. Fresh p95 is 34.754 ms, so P5.4
  is presently failing. This performance failure was measured and documented, not optimized away.
- The baseline request referred to uncommitted P7.1 files, but the worktree was clean and P7.1/P7.2
  were already committed.
- Explicit live HTTP transcripts for every malformed JWT variant and every cross-tenant mutation
  endpoint were not separately captured; their fresh automated assertions passed. The second-user
  live approval action was also not executed, as noted above.
