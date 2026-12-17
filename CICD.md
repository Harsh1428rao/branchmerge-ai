# Phase 10: CI/CD with GitHub Actions — from Mac to Docker server

## A. What happens automatically?

```
Developer push / pull request
  -> CI: frontend build, unit tests, fresh+legacy DB smoke, bounded load probes
  -> Fix failing checks before merging to main
  -> Tag v1.0.0-rc.1
  -> Release: validate tag/version/main ancestry, rerun CI
  -> Build/push backend + web to GitHub Container Registry (GHCR)
  -> Smoke-check exact published digests; save release manifest
  -> Optional manual production deployment from a successful release run
  -> SSH to prepared target, stop writes, backup DB, start digest-pinned images
  -> Internal readiness check and operator HTTPS validation
```

CI is continuous integration: feedback on changes and compatibility. CD here is continuous delivery: tested release source is packaged and published automatically. The final production rollout is manual and optionally reviewer-gated, rather than automatic deployment of every commit. This avoids unintended live changes while you have no hosting server.

Workflows:
- .github/workflows/ci.yml: ordinary commits/PRs, demo tests only, read-only GitHub contents permission.
- .github/workflows/release.yml: tag pushes; requires all CI jobs to pass before package publishing; package write access only for publish job. GitHub supplies GITHUB_TOKEN to authenticate to GHCR. Images are named after your actual repo (lowercased), not hardcoded to someone else's account.
- .github/workflows/deploy.yml: manual on main; validates release-run artifact before using production SSH secrets. Set an explicit enable variable. It never runs on pull_request.

Official guidance:
- https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images
- https://docs.github.com/en/actions/concepts/workflows-and-actions/deployment-environments
- https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments

## B. Push the project from your Mac

1. Upgrade and test v1.0.0-rc.1 locally (UPGRADE.md).
2. Create your own repository named branchmerge-ai at GitHub, preferably private until you're ready to share. Don't initialize it with a README if pushing an existing local history into an empty repo.
3. Open your existing project folder, not the extracted parent folder:

```bash
cd ~/Downloads/branchmerge-ai
git status
git remote -v
```

If Git has not yet been initialized:
```bash
git init -b main
```

Set a remote only if origin does not exist. Use your own repository URL, e.g.:
```bash
git remote add origin https://github.com/Harsh1428rao/branchmerge-ai.git
```

If origin already exists, confirm it points to the intended repo; don't overwrite the remote blindly. For a repo already containing commits, pull/rebase or create a branch as appropriate rather than force pushing. Work on main (release verification expects main). If currently on another branch, merge via pull request to main.

```bash
git check-ignore -v .env .env.production
git ls-files .env .env.production
```

The latter command should print nothing. If an old environment file was already tracked, remove that file from the Git index (not the disk), commit the removal and rotate any previously exposed secrets. For example `git rm --cached .env` only applies when .env is tracked. Never push your JWT_SECRET, Groq API key, backup dumps, Grafana admin password or SSH keys.
Review staged files, commit and push:
```bash
git add .
git diff --cached --stat
git status --short
git commit -m "Phase 10: release candidate CI/CD and account hardening"
git push -u origin main
```

In GitHub, open your repo → Actions → BranchMerge CI. The frontend job and two integration matrix jobs should pass. Watch logs if a job fails. Enable branch protection/rulesets for main and require the CI jobs where your GitHub plan supports it. Don't tag a failing commit. GitHub Actions usage/runner limits depend on your repository/account plan.

## C. Trigger a release and view Docker images

After main is green:
```bash
git checkout main
git pull --ff-only origin main
git tag -a v1.0.0-rc.1 -m "BranchMerge AI release candidate"
git push origin v1.0.0-rc.1
```

A tag must match backend/VERSION (without v in that file). Don't move an old release tag to a different commit; create a new version and tag for a fix. The tag-push workflow runs CI again, then publishes the backend and frontend. For a repository named exactly Harsh1428rao/branchmerge-ai, the tags would look like:
```text
ghcr.io/harsh1428rao/branchmerge-ai-backend:v1.0.0-rc.1
ghcr.io/harsh1428rao/branchmerge-ai-web:v1.0.0-rc.1
```

The registry paths are computed dynamically in the workflow. GitHub Package visibility and permissions depend on repository/package settings. If private, authorize the deployment host to read the packages. The pipeline uses GITHUB_TOKEN for publishing; no personal access token required solely for the workflow. If GitHub organization/repository settings prohibit publishing/creating packages, adjust authorized package permissions. Do not grant unrestricted repository secrets.

After the release succeeds, download the workflow artifact named release-manifest (30-day retention). It contains the exact backend and web digest references, commit SHA and version. Keep a secure copy of the manifest and run ID for release records. The API and worker run the same backend image with different commands. The web image contains Caddy and the built static application. The file compose.release.yaml uses images instead of local builds.

## D. Optional production server setup (not required on your Mac)

Choose a Linux AMD64 VPS/server, install Docker Engine + Compose plugin, provision a dedicated deployment account, configure firewall, and point a real hostname DNS record to the server. Only necessary SSH and 80/443 should be reachable. Keep DB/Redis internal. Docker control is effectively privileged; use a dedicated deployment host/account and do not share credentials.

Prepare /opt/branchmerge (owned by deployment user), copy compose.release.yaml, deploy/release.sh and .env.production.example from main to it. This must be a trusted reviewed copy; update these operator files deliberately when their deployment format changes. Create .env.production from .env.production.example, fill actual APP_DOMAIN (hostname, no scheme/path), separate randomly generated POSTGRES_PASSWORD and JWT_SECRET, provider config, and DEMO_MODE. Use random URL-safe hex for DB password. Keep chmod 600. Keep production registration disabled; provision accounts as operator only.

```bash
cd /opt/branchmerge
cp .env.production.example .env.production
chmod 600 .env.production
# Edit .env.production with real hostname/credentials.
printf '%s\n' 'ghcr.io/harsh1428rao/branchmerge-ai' > deploy/.image-prefix
chmod 600 deploy/.image-prefix
```

Use your actual lowercased repository path. For private images, authorize read-only GHCR access on the host via a suitable package-read credential and docker login ghcr.io; never place the token in a shell command or Git file. The host needs Docker, Compose, Bash and flock. Plan disk capacity for images and backups. Keep copies of backups encrypted and off-host; the script only creates a local archive and lists it as an integrity check, which is not a complete restore test.

You can first deploy manually using the downloaded digest values:
```bash
bash deploy/release.sh 'BACKEND_FULL_DIGEST_REF_FROM_MANIFEST' 'WEB_FULL_DIGEST_REF_FROM_MANIFEST' 'COMMIT_SHA_FROM_MANIFEST'
```
This refuses tags or unapproved image namespaces. It uses the separate branchmerge-prod project/volume, with production DB backups under backups/. It does not migrate your development database. It doesn't remove old releases or containers' data automatically. Verify https://YOUR_DOMAIN/api/ready externally after deploy; internal health alone does not prove DNS or TLS. To provision the first account after a successful release:
```bash
docker compose --project-name branchmerge-prod --env-file .env.production --env-file .release.env -f compose.release.yaml exec api python create_account.py
```
The interactive operator supplies account credentials locally. Do not enable public signup just to initialize the app.

## E. Configure the optional GitHub deployment workflow

In GitHub → Settings → Environments, create environment production. Restrict deployments to main. Configure required reviewers if your plan and repository visibility allow it (required reviewers are not universally available on private repositories). Otherwise rely on manual dispatch, limited repository write access and the explicit enable switch; keep deployment disabled until you have an appropriate approval process.

After you have tested the manual deployment on a staging/server host, add environment variables/secrets:
| Name | Type | Value |
|---|---|---|
| PRODUCTION_DEPLOY_ENABLED | Variable | true, only when ready |
| DEPLOY_SSH_HOST | Secret | host name or IPv4 address |
| DEPLOY_SSH_USER | Secret | dedicated deployment username |
| DEPLOY_SSH_PORT | Secret | 22 or configured SSH port |
| DEPLOY_SSH_KEY | Secret | dedicated private SSH key, with matching public key authorized server-side |
| DEPLOY_SSH_KNOWN_HOSTS | Secret | trusted host-key known_hosts line(s), verified against host fingerprint independently |

Use a deployment key for that account only, not a personal SSH key. Verify the SSH server key out of band (server console or hosting control panel); don't disable StrictHostKeyChecking or blindly trust a fetched key. Runner connects to /opt/branchmerge and passes only validated digest references and commit SHA. The server must be reachable from the runner. The deployment script takes a host-side lock and GitHub also serializes production runs. Never run this workflow against a sensitive production system before a staging dress rehearsal.

In Actions → BranchMerge Release, select the successful tag run. Copy its numeric run ID from the URL /actions/runs/<number>. Then Actions → BranchMerge Deploy → Run workflow, select main, and enter that run ID. On environments with required reviewers configured, approval is needed before deployment secrets become accessible. If no host is configured, stop after CI and release; deployment is optional.

## F. Failure and rollback

CI failure: fix source/test, commit on a branch, rerun CI. Tag release failure: no deploy manifest should be used; diagnose logs and release a new version. If an image was pushed but a later smoke check failed, the successful release manifest is not produced and automated deployment must not use that run.

Deploy failure after stopping services: inspect server logs. The prior successful .release.env receipt is retained; .release.pending.env identifies the attempted release. A backup was taken before applying new migrations (unless the backup step itself failed, in which case the app remains stopped and no migration is attempted). Do not automatically restore the DB or start an older API over a newer schema. Migration checks reject a database version newer than that API. Decide whether to fix forward or restore a validated backup to an isolated/new database before reverting; a destructive restore can lose subsequent changes. This is manual recovery, not automatic rollback or a zero-downtime pipeline.

Useful inspection commands after a successful deployment:
```bash
docker compose --project-name branchmerge-prod --env-file .env.production --env-file .release.env -f compose.release.yaml ps
docker compose --project-name branchmerge-prod --env-file .env.production --env-file .release.env -f compose.release.yaml logs --tail=100 api worker
```

## G. Validation limits

Build workspace: 116 unit tests passed; Docker absent, so the actual CI workflow, GHCR publish, external SSH and Caddy certificate issuance were not run here. GitHub Actions files were syntax parsed, not executed. The first real GitHub CI run and local demo integration test are mandatory before deploying. No real deployment target or credentials were supplied, and no deployment was performed. This candidate intentionally requires manual approval/configuration and does not provide a production security certification.
