# Measured Results

## Gateway benchmark

The direct scenario posts `{"number": 7}` to the standalone mock tool's
`/github.read_issue` endpoint. The gateway scenario obtains a fresh RS256 token outside the
timed sample, then posts the same arguments to `/call`. The timed gateway request validates
the JWT, checks revocation and one-time token use in Redis, resolves the grant and tool in
PostgreSQL, charges the Redis budget, obtains an allow decision from OPA, inserts and commits
the hash-chained audit row, and forwards to that same mock-tool endpoint.

Hardware: Apple M4 (`arm64`), Docker Desktop. Each run used 5 concurrent k6 virtual users for
10 seconds. OPA used the native `linux/arm64` manifest of `openpolicyagent/opa:1.0.1-static`.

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

This final native-arm64 confirmation followed the required five-run set; it does not replace the
five-run gate verdict below.

| Run | Iterations | Direct p50/p95 ms | Gateway p50/p95 ms | Overhead p50/p95 ms | Gate |
|---:|---:|---:|---:|---:|---:|
| 1 | 419 | 1.425 / 2.813 | 12.996 / 32.231 | 11.571 / 29.418 | FAIL |
| 2 | 433 | 1.278 / 2.742 | 12.240 / 35.716 | 10.962 / 32.974 | FAIL |
| 3 | 399 | 1.718 / 5.189 | 16.631 / 42.307 | 14.913 / 37.119 | FAIL |
| 4 | 455 | 1.233 / 2.260 | 12.163 / 26.531 | 10.930 / 24.271 | FAIL |
| 5 | 482 | 1.122 / 2.302 | 11.683 / 28.014 | 10.562 / 25.712 | FAIL |

All 2,188 calls returned the expected status and produced 2,188 ordered audit inserts and budget
charges. OPA-down and Redis-down remained fail-closed. The unchanged `<20 ms` p95 gate failed in
5/5 repetitions. A realistic development-host budget from these results is `<35 ms` p95 (four of
five pass); this is documentation, not a gate change. If a stability-based rule is desired,
propose comparing the median of five p95 overheads (measured 29.418 ms) to an explicitly approved
budget; do not silently replace the current per-run 20 ms gate.

## Stage profile and OPA architecture comparison

`Server-Timing` measured JWT validation, Redis revocation/replay, database resolution, budget,
OPA, ordered audit commit, and upstream forwarding. In native run 5 their p95 values were 0.663,
1.020, 4.820, 0.905, 2.560, 11.450, and 2.390 ms respectively. The synchronous hash-chain audit
transaction is the dominant cost. It remains on the critical path so decisions cannot be lost and
the per-organization advisory lock preserves strict ordering.

A controlled 5-VU/10-second comparison on the same optimized code forced OPA to `linux/amd64`:
467 iterations, OPA average/p95 2.72/2.61 ms, total overhead p50/p95 11.11/20.13 ms. Native run 5
OPA average/p95 was 1.28/2.56 ms, so emulation inflated mean OPA time by 112.5% while p95 changed
by only 2.0%. The single comparison's total p95 was lower than the native repetitions, showing
host jitter dominates tail latency; only the isolated OPA mean supports an emulation estimate.
