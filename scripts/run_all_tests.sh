#!/usr/bin/env bash
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PYTHON="${PYTHON_BIN:-$ROOT/.venv/bin/python}"
ALEMBIC="${ALEMBIC_BIN:-$ROOT/.venv/bin/alembic}"
declare -a LAYERS=()
declare -a RESULTS=()

run_layer() {
  local layer="$1"
  shift
  echo "== Layer $layer =="
  if "$@"; then
    LAYERS+=("$layer")
    RESULTS+=("PASS")
  else
    LAYERS+=("$layer")
    RESULTS+=("FAIL")
  fi
}

layer_a() {
  "$PYTHON" -m pytest -q tests/unit tests/test_agent_identity.py tests/test_audit.py tests/test_budgets.py tests/test_guardrails.py &&
    "$PYTHON" -m scripts.evaluate_guardrails &&
    docker run --rm -v "$ROOT/policies:/policies:ro" openpolicyagent/opa:1.0.1-static test /policies -v
}
layer_b() {
  "$PYTHON" -m scripts.ensure_test_database &&
    DATABASE_URL=postgresql+psycopg://control_plane:local-development-only@localhost:5432/control_plane_test "$ALEMBIC" downgrade base &&
    DATABASE_URL=postgresql+psycopg://control_plane:local-development-only@localhost:5432/control_plane_test "$ALEMBIC" upgrade head &&
    DATABASE_URL=postgresql+psycopg://control_plane:local-development-only@localhost:5432/control_plane_test "$PYTHON" -m scripts.seed &&
    "$PYTHON" -m pytest -q tests/test_auth.py tests/test_permissions.py tests/test_registry.py tests/test_governance_routes.py tests/test_approvals.py tests/test_budgets.py tests/test_revocation.py
}
layer_c() {
  "$PYTHON" -m pytest -q tests/gateway tests/test_gateway.py tests/test_mock_tools.py tests/test_opa_fail_closed.py tests/test_revocation.py tests/test_secrets.py tests/test_budgets.py &&
    "$PYTHON" -m scripts.chaos_test
}
layer_d() {
  "$PYTHON" -m scripts.generate_authz_scenarios &&
    "$PYTHON" -m pytest -q tests/authz tests/attacks tests/test_audit.py tests/test_secrets.py tests/gateway/test_failure_modes.py &&
    "$PYTHON" -m tests.attacks.run_attacks &&
    ! docker compose logs api gateway | rg -i 'verification-secret|agent-secret|local-development-only|Bearer ey|api[_-]?key'
}
layer_e() { "$PYTHON" -m pytest -q tests/test_sdk.py && "$PYTHON" -m scripts.test_live_sdk_cli; }
layer_f() {
  npm run lint --prefix web && npm run build --prefix web && npm test --prefix web &&
    npm run test:e2e --prefix web
}
layer_g() { "$PYTHON" -m pytest -q tests/test_observability.py && "$PYTHON" -m scripts.test_live_observability; }
layer_h() {
  "$PYTHON" -m pytest -q tests/test_deployment.py tests/test_documentation.py tests/test_dev_session.py tests/test_compose_images.py tests/test_web_config.py tests/test_ci_workflow.py &&
    docker compose config --quiet && docker compose build api gateway web && npm run build --prefix web && npm test --prefix web &&
    { if command -v flyctl >/dev/null; then flyctl config validate -c fly.toml; else echo "SKIP: flyctl is absent; static Fly validation passed"; fi; }
}
layer_i() { "$PYTHON" -m scripts.run_performance_three; }

if [[ "${SKIP_STACK_SETUP:-0}" != "1" ]]; then
  docker compose down
  docker compose up --detach --wait
  "$ALEMBIC" upgrade head
  "$PYTHON" -m scripts.seed
fi

if [[ -n "${ONLY_LAYER:-}" ]]; then
  case "$ONLY_LAYER" in
    A) run_layer A layer_a ;; B) run_layer B layer_b ;; C) run_layer C layer_c ;;
    D) run_layer D layer_d ;; E) run_layer E layer_e ;; F) run_layer F layer_f ;;
    G) run_layer G layer_g ;; H) run_layer H layer_h ;; I) run_layer I layer_i ;;
    *) echo "unknown ONLY_LAYER=$ONLY_LAYER"; exit 2 ;;
  esac
else
  run_layer A layer_a
  run_layer B layer_b
  run_layer C layer_c
  run_layer D layer_d
  run_layer E layer_e
  run_layer F layer_f
  run_layer G layer_g
  run_layer H layer_h
  run_layer I layer_i
fi

printf '\n%-8s | %s\n' "LAYER" "RESULT"
printf '%-8s-+-%s\n' "--------" "------"
failed=0
for index in "${!LAYERS[@]}"; do
  printf '%-8s | %s\n' "${LAYERS[$index]}" "${RESULTS[$index]}"
  if [[ "${RESULTS[$index]}" != PASS ]]; then failed=1; fi
done
if [[ "$failed" -eq 0 ]]; then
  echo "FINAL VERDICT: PASS"
else
  echo "FINAL VERDICT: FAIL"
fi
exit "$failed"
