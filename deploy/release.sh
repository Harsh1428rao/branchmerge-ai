#!/usr/bin/env bash
# Run on the dedicated target Linux host, not on the Mac development stack.
set -euo pipefail
umask 077
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[[ $# -eq 3 ]] || { echo "Usage: release.sh BACKEND_DIGEST_REF WEB_DIGEST_REF COMMIT"; exit 2; }
backend=$1
web=$2
commit=$3
[[ "$backend" =~ ^ghcr\.io/[a-z0-9_.-]+/[a-z0-9_.-]+-backend@sha256:[a-f0-9]{64}$ ]]
[[ "$web" =~ ^ghcr\.io/[a-z0-9_.-]+/[a-z0-9_.-]+-web@sha256:[a-f0-9]{64}$ ]]
[[ "$commit" =~ ^[a-f0-9]{40}$ ]]
[[ -s deploy/.image-prefix && -s .env.production ]] || { echo "Prepare .env.production and deploy/.image-prefix first."; exit 1; }
prefix="$(< deploy/.image-prefix)"
[[ "$backend" == "$prefix"-backend@sha256:* && "$web" == "$prefix"-web@sha256:* ]] || { echo "Image namespace is not approved."; exit 1; }
command -v flock >/dev/null
exec 9>.deploy.lock
flock -n 9 || { echo "Another deployment is running."; exit 1; }
export BACKEND_IMAGE="$backend" WEB_IMAGE="$web"
dc=(docker compose --project-name branchmerge-prod --env-file .env.production -f compose.release.yaml)
"${dc[@]}" config --quiet
mkdir -p backups
# Pull before scheduling downtime. Never build or promote a mutable latest tag.
"${dc[@]}" pull api worker web
"${dc[@]}" up -d --wait --wait-timeout 120 db redis
# No writes from API/worker during snapshot and schema upgrade.
"${dc[@]}" stop web api worker
backup="backups/pre-$(date -u +%Y%m%dT%H%M%SZ)-${commit:0:12}.dump"
tmp="$backup.partial"
trap 'if [[ -e "$tmp" ]]; then rm -f "$tmp"; fi' EXIT
"${dc[@]}" exec -T db pg_dump -U postgres -d branchmerge -Fc > "$tmp"
"${dc[@]}" exec -T db pg_restore -l < "$tmp" >/dev/null
mv "$tmp" "$backup"
printf 'BACKEND_IMAGE=%s\nWEB_IMAGE=%s\nRELEASE_COMMIT=%s\n' "$backend" "$web" "$commit" > .release.pending.env
# Failed migrations/startups do not overwrite the previous release receipt.
"${dc[@]}" up -d --no-build --wait --wait-timeout 300 api worker web
"${dc[@]}" exec -T api python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/ready",timeout=10).read().decode())'
if [[ -f .release.env ]]; then cp .release.env .release.previous.env; fi
mv .release.pending.env .release.env
echo "Release deployed internally: $commit. Verify HTTPS externally; backup: $backup"
