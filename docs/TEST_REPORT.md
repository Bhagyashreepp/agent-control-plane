# Test Report — 2026-12-01

## Verdict

**PASS.** All nine layers passed in three consecutive executions of
`scripts/run_all_tests.sh`. The runs reused the healthy Agent Control Plane Compose
stack with `SKIP_STACK_SETUP=1`.

| Layer | Measured coverage/count | Run 1 | Run 2 | Run 3 |
| --- | --- | --- | --- | --- |
| A Unit | 20 pytest + 7 Rego; 30 positive/30 negative guardrail fixtures | PASS | PASS | PASS |
| B API integration | 35 pytest; migration down/up and seed | PASS | PASS | PASS |
| C Gateway | 11 pytest + 2 live chaos outages | PASS | PASS | PASS |
| D Security/attack | 222 authz cases/properties, 9 pytest, 6 attack classes, log scan | PASS | PASS | PASS |
| E SDK/CLI | 4 pytest + 1 live end-to-end workflow covering all 4 commands | PASS | PASS | PASS |
| F Web | lint/build, 3 component/source checks, 3 live Playwright flows | PASS | PASS | PASS |
| G Observability | 2 pytest + live metrics/Grafana/span verification | PASS | PASS | PASS |
| H Deployment/docs | 21 pytest, 3 image builds, 3 web checks | PASS | PASS | PASS |
| I Performance | 5 k6 runs per execution at 5 VUs + chaos | PASS | PASS | PASS |

Traceability coverage is 100%: all 21 SPEC items (P0.1–P7.2), all API/gateway
route groups, and every visible dashboard control are mapped in `docs/TEST_PLAN.md`.
Statement/code coverage was not measured because no coverage threshold or coverage plugin is
configured; inventing a percentage would be misleading.

## Performance results

Each full runner execution collected five benchmarks at five concurrent k6 users on
Apple Silicon. Every iteration had a matching ordered audit insert and Redis budget
charge. Layer I passed when the median p95 overhead was strictly below 35 ms and the
OPA and Redis outage checks denied calls.

| Runner | All p95 overheads (ms), in execution order | Median (ms) | Iterations | Verdict |
| --- | --- | ---: | ---: | --- |
| 1 | 34.108, 17.151, 18.365, 24.384, 25.164 | 24.384 | 2,476 | PASS |
| 2 | 23.583, 17.922, 22.576, 20.185, 20.288 | 20.288 | 2,652 | PASS |
| 3 | 18.577, 19.091, 19.178, 19.528, 27.014 | 19.178 | 2,677 | PASS |

The final execution’s per-run p50 and p95 measurements, iteration counts, and concurrency
are in [performance_runs.json](performance_runs.json). The 35 ms budget comes from a
29.418 ms calibration median and 5.582 ms of headroom. The synchronous ordered audit
commit remains on the request path to durably preserve decision order.

## Defects found and fixed

- Logout discarded the Keycloak ID token and left SSO active; fixed with end-session URL,
  cookie deletion, post-logout redirect registration, identity header, and signed-out UI.
- Malformed JWTs and unknown signing-key IDs could escape gateway authentication as 500s;
  fixed to return 401 and covered by failure-mode regressions.
- SDK forced refresh could underflow `datetime.min - 30 seconds`; fixed and covered both
  directly and against the live split API/gateway stack.

## Failures, flakes, and known gaps

- Layer H passed. `flyctl` was absent and optional platform validation printed a clear skip;
  local static validation and all image builds passed.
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
