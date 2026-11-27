# Release Checklist

## Verified

- Three recreated-stack runs: layers A–H pass consistently; functional tests, migrations,
  authorization, attacks, audit integrity, web E2E, observability, images, and docs pass.
- Production API/gateway/web images build, run non-root, and declare health checks.
- Production Compose has required environment configuration, secure cookies, configurable HTTPS
  redirects and CORS, no default secrets, no development session helper, and no dev Keycloak mode.
- Native arm64 OPA, fail-closed OPA/Redis chaos, and ordered audit evidence are verified.
- Repository and Git-history signature scans found no tokens, private keys, or real credentials;
  `.env`, `.env.*`, and `.DS_Store` are ignored.

## Unverified

- No image was pushed and no host was deployed; hosting remains undecided.
- Provider control planes, DNS, TLS, managed service connectivity, backups, restore, and scaling
  are unverified. Fly platform validation was skipped because `flyctl` is absent.

## Known limitations

- Layer I fails the unchanged `<20 ms` p95 overhead gate. The mandatory ordered audit commit is
  the dominant stage. See `docs/results.md` for all measurements and the unapproved budget/gate
  proposals.
- Capacity, multi-region consistency, and disaster recovery have not been production-tested.

## Push and deploy after a host is chosen

1. Resolve or explicitly accept the Layer I blocker; rerun `scripts/run_all_tests.sh` three times.
2. Review `git status`, commits, and `docs/TEST_REPORT.md`; create the release tag.
3. Push the branch and tag to the selected remote; let CI finish before publishing images.
4. Build immutable API, gateway, and web images from the tag and push them to the chosen registry.
5. Provision PostgreSQL, Redis, OPA, and Keycloak; configure DNS, TLS, backups, secrets, HTTPS
   redirect URIs, CORS origins, and the mounted RS256 key as described in `docs/DEPLOY.md`.
6. Run `alembic upgrade head` as the release job, start services, and verify every health check.
7. Re-run smoke, fail-closed, audit verification, metrics, login/logout, and a governed tool call;
   enable agent traffic only after all pass.
