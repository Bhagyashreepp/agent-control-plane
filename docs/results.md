# Measured Results

## Gateway benchmark

The direct scenario posts `{"number": 7}` to the standalone mock tool's
`/github.read_issue` endpoint. The gateway scenario obtains a fresh RS256 token outside the
timed sample, then posts the same arguments to `/call`. The timed gateway request validates
the JWT, checks revocation and one-time token use in Redis, resolves the grant and tool in
PostgreSQL, charges the Redis budget, obtains an allow decision from OPA, inserts and commits
the hash-chained audit row, and forwards to that same mock-tool endpoint.

The run used 5 concurrent k6 virtual users for 10 seconds. OPA ran as an amd64 container under
emulation on an Apple Silicon host.

| Metric | Measured value |
|---|---:|
| Completed gateway iterations | 479 |
| Audit rows inserted | 479 |
| Redis budget calls recorded | 479 |
| Direct p50 | 1.505 ms |
| Direct p95 | 3.715 ms |
| Gateway p50 | 13.182 ms |
| Gateway p95 | 38.468 ms |
| Gateway overhead p50 | 11.677 ms |
| Gateway overhead p95 | 34.754 ms |
| OPA-down fail-closed | true |
| Redis-down fail-closed | true |
