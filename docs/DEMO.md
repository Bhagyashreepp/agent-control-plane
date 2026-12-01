# Demo Script

## Goal

Show that an agent can call only an explicitly granted tool, destructive work requires human
approval, revocation blocks the next call, and every decision is observable and auditable.

## Preparation

From the repository root, prepare and verify the local stack:

```bash
python -m scripts.generate_dev_key
docker compose up --build --detach --wait
.venv/bin/alembic upgrade head
.venv/bin/python -m scripts.seed
.venv/bin/python -m pytest -q
```

Start the observability profile, then keep the dashboard (`http://localhost:3000`), Grafana
(`http://localhost:3001`), and a terminal
visible. Use a seeded or test-created agent credential; never put its secret on screen or in logs.

## Walkthrough

1. **Orient the audience.** In the dashboard, show agents, tools, grants, policies, approval
   queue, audit log, kill switch, and unused-grant access review.
2. **Show deny by default.** Call a registered tool without a matching grant. Expect HTTP 403
   with `grant required`, a denial metric increment, and a hash-chained audit decision.
3. **Grant least privilege.** Add only the development grant for `github.read_issue`, obtain a
   fresh agent token, and call it through `POST /call`. Expect HTTP 200 and a tool result.
4. **Exercise policy.** Attempt read-only and mutating SQL inputs. Expect read-only policy to
   allow the safe shape and deny the mutation.
5. **Exercise approval.** Call destructive `sql.drop_table`. Expect a pending approval instead
   of tool execution. Approve as a different approver identity, then repeat with rejection or
   timeout to show both terminal paths.
6. **Use the kill switch.** Revoke the agent from the dashboard or `cpctl revoke AGENT_ID`.
   Retry immediately and expect authentication denial on the next call.
7. **Verify evidence.** Use the audit-log verify action, inspect Prometheus/Grafana call and
   denial metrics, and point to the recorded [measured results](results.md).

## Expected outcomes

- Ungranted, cross-tenant, expired-token, revoked, over-budget, and policy-denied calls do not reach
  the tool.
- Destructive work cannot self-approve and does not execute before approval.
- Sensitive inputs are redacted from decision logs, and suspicious tool output is blocked.
- The audit-chain verifier succeeds before tampering; the automated tampering test detects a
  modified record.

## Recovery and reset

Reset the public demo tenant without deleting its append-only audit history:

```bash
.venv/bin/python -m scripts.reset_demo
```

The reset restores the read-only demo grant and hourly limits, clears revocation and budget
counters, and leaves the audit chain intact. For a failed local dependency, restore it with
`docker compose up --detach --wait` and repeat the affected step. Production rollout and rollback
steps are in the [deployment guide](DEPLOY.md).
