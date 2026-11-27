# Test Report — 2026-11-26

## Verdict

**FAIL.** Three consecutive `scripts/run_all_tests.sh` executions produced the same
layer verdict: A–G passed; H and I failed. No threshold or test was weakened.

| Layer | Measured coverage/count | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- | --- |
| A Unit | 11 pytest + 7 Rego; 30 positive/30 negative guardrail fixtures | PASS | PASS | PASS |
| B API integration | 31 pytest; migration down/up and seed | PASS | PASS | PASS |
| C Gateway | 8 pytest + 2 live chaos outages | PASS | PASS | PASS |
| D Security/attack | 222 authz cases/properties, 9 pytest, 6 attack classes, log scan | PASS | PASS | PASS |
| E SDK/CLI | 4 pytest + 1 live end-to-end workflow covering all 4 commands | PASS | PASS | PASS |
| F Web | lint/build, 3 component/source checks, 3 live Playwright flows | PASS | PASS | PASS |
| G Observability | 2 pytest + live metrics/Grafana/span verification | PASS | PASS | PASS |
| H Deployment/docs | 12 pytest, 3 image builds, 3 web checks | FAIL | FAIL | FAIL |
| I Performance | 3 k6 runs/run at 5 VUs + chaos | FAIL | FAIL | FAIL |

Traceability coverage is 100%: all 21 SPEC items (P0.1–P7.2), all API/gateway
route groups, and every visible dashboard control are mapped in `docs/TEST_PLAN.md`.
Statement/code coverage was not measured because no coverage threshold or coverage plugin is
configured; inventing a percentage would be misleading.

## Performance results

Each full runner invocation executed the benchmark three times. All calls returned the expected
status and every iteration had a matching audit insert and Redis budget charge.

| Runner | p95 overheads (ms) | Gate failures | Verdict |
| --- | --- | --- | --- |
| 1 | 27.116, 17.767, 17.602 | 1/3 | FAIL |
| 2 | 40.305, 16.321, 29.097 | 2/3 | FAIL |
| 3 | 19.156, 22.510, 20.409 | 2/3 | FAIL |

The final detailed p50/p95, iteration, and concurrency artifact is
`docs/performance_runs.json`. The required gate remains strictly below 20 ms.

## Defects found and fixed

- Logout discarded the Keycloak ID token and left SSO active; fixed with end-session URL,
  cookie deletion, post-logout redirect registration, identity header, and signed-out UI.
- Malformed JWTs and unknown signing-key IDs could escape gateway authentication as 500s;
  fixed to return 401 and covered by failure-mode regressions.
- SDK forced refresh could underflow `datetime.min - 30 seconds`; fixed and covered both
  directly and against the live split API/gateway stack.

## Failures, flakes, and known gaps

- Layer H: `flyctl` is not installed, so `flyctl config validate -c fly.toml` could not run.
  Static TOML/deploy checks and Docker builds passed, but are not reported as a substitute.
- Layer I: the p95 overhead gate failed in every complete runner execution. Performance is
  variable, but this is a repeated product failure rather than a test flake.
- Functional flaky tests: none across the three complete runner executions.
- The dashboard has one application page. Its three component checks are source/standalone
  production-render checks rather than a full DOM interaction suite; the live Playwright suite
  supplies interaction coverage.
- The attack runner's confused-deputy and cross-tenant summary entries remain simplified
  predicates; live gateway tenant isolation is separately covered by gateway/API tests.
- Cross-tenant behavior is exercised for registry reads and grant creation plus authorization
  properties, but there is not a distinct foreign-tenant HTTP case for every mutation route.
- No code-coverage percentage is available; traceability mapping is complete, but that is not
  equivalent to line/branch coverage.
