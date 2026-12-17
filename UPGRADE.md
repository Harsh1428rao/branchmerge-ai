# BranchMerge AI Phase 10 — v1.0.0-rc.1

Release candidate based on v0.9.0, not a certified production release. This phase adds GitHub Actions release and optional deployment workflows, a registry-only Compose stack, pre-deployment database backup, digest-pinned promotion, shared database-backed authentication rate limits and a password-change dialog that revokes all sessions.

## 1. Upgrade your existing Mac development project

Download the changes-only archive and run from the existing branchmerge-ai directory.

```bash
docker compose exec -T db pg_dump -U postgres -d branchmerge -Fc > branchmerge-before-v10.dump
docker compose stop api worker web
unzip -o ~/Downloads/branchmerge-ai-v1.0.0-rc.1-changes.zip -d .
docker compose up -d --build
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

Expect version 1.0.0-rc.1 and readiness true with your current working provider configuration. Keep existing .env, JWT_SECRET and database volume. Do not run docker compose down -v. Migrations 0001 and 0002 are unchanged. 0003 creates a table and index for shared auth admission counters. Pre-existing accounts, sessions, workspaces, messages and jobs are preserved.

Monitoring remains optional. This release uses port 3001 by default, so it works with your prior local Grafana fix. In .env optionally set GRAFANA_PORT=3001 and keep your existing GRAFANA_ADMIN_PASSWORD. Run:
```bash
docker compose -f compose.yaml -f compose.monitoring.yaml up -d --build
```

Use Grafana at http://localhost:3001 (or your chosen port).

## 2. Tests

```bash
docker compose exec -T api python -m unittest discover -s tests -v
docker compose exec -T db psql -U postgres -d branchmerge -c "SELECT version,name,applied_at FROM schema_migrations ORDER BY version;"
```

There are 116 local unit tests, including 3 release manifest tests that run from a repository checkout rather than the backend-only Docker image (those 3 are skipped in the container and run separately by CI). For the no-provider integration smoke test, set DEMO_MODE=true, recreate both API and worker, then run:
```bash
docker compose exec -T api python tests/security_smoke.py
docker compose exec -T api python tests/ops_smoke.py
```
Restore DEMO_MODE=false after testing. Test the UI password-change dialog using a disposable account. From two signed-in browser profiles, change the password in one. Both sessions become invalid; old password fails; new password signs in. Be sure you know your new password before changing it. Password recovery by email is not implemented and should not be assumed to work.

## 3. GitHub Actions architecture

CI runs on branch pushes, pull requests and manual dispatch, and can be called by the release pipeline. CI builds the frontend, runs unit tests, and uses disposable PostgreSQL/Redis/API/worker stacks in a fresh and a v0.8 legacy scenario. Tests execute in demo mode; no Groq/OpenAI secrets or paid calls. The release workflow runs only when a tag vX.Y.Z or vX.Y.Z-rc.N is pushed. It verifies the exact backend/VERSION and that the tagged commit is reachable from main, invokes the reusable CI, then publishes linux/amd64 images to GHCR using the workflow's GITHUB_TOKEN with package write permissions.

The release job publishes backend and web images separately. The backend image serves API and worker. It then smoke-checks the published backend digest with unit tests, and checks the web digest has its static bundle and valid Caddy config. These exact-image smoke tests are separate from the more extensive CI integration tests, which run on images built from the same source. It publishes a release-manifest.json workflow artifact with the two digest references, version, Git commit and run ID. Only a successful release run with that artifact is eligible for the automated deployment workflow. Tags are human-friendly labels and can be retagged; the SHA-256 digest is the deployment identity.

The deployment workflow is an independent manual workflow_dispatch on main. It verifies the selected release-run ID, origin repository, workflow name/path, successful outcome, commit and repository-specific image digests. It references the production environment, requires PRODUCTION_DEPLOY_ENABLED=true from that environment, and uses a host-key-verified SSH connection to /opt/branchmerge on a prepared Linux host. The release script backs up the database, verifies the backup archive listing, stops API/worker for migration safety, starts the digest-pinned release and verifies internal API readiness. It records the successful release locally. It does not automatically restore backups or downgrade a migrated database.

No deployment to GitHub or a server has been performed for you. No SSH host secrets are included. Your Mac uses the local build workflow regardless of registry publishing. The current registry build targets Linux AMD64; choose and test multi-arch publishing separately if your server is ARM64.

## 4. Publishing to your own GitHub repository

See CICD.md for exact commands and host setup. Use a private repository while developing if you have not reviewed the source for sensitive information. No API credentials should be committed; check `git ls-files .env .env.production` before pushing. If files were previously tracked, remove them from the index and rotate any secrets that were published.

## 5. Remaining release work

This version does **not** add SMTP/email verification, password recovery, per-user provider keys, or full portable tree import. The account password-change feature requires current credentials. Provider configuration remains server-side. Rate admission counters are PostgreSQL-backed and use HMAC identifiers with a five-minute window; they are per source/IP and source+identity, not comprehensive botnet protection. Behind Caddy, without additional trusted proxy configuration, the API can see the common proxy address; that makes the per-IP limit an aggregate limit rather than reliable client attribution. Do not blindly trust forwarding headers. Extend edge and account-level rate limiting before inviting public users.

Unit tests and syntax checks were run in the build workspace. Docker, live SQL integration, real GH Actions runs, GHCR publishing, SSH deployment, Caddy TLS and backup restores must be validated on your own Mac, CI and staging server. The supplied GitHub Actions use versioned action tags (not audited immutable commit pins); dependency lockfiles, image digests for infrastructure services, image security scanning/SBOMs, regulated secrets management, tested encrypted/off-host backups, least-privilege DB role, password recovery/verification, tenant isolation review and staged restore drills remain launch gates. Do not treat this candidate as a hardened public release.
