#!/usr/bin/env sh
set -eu
. "$(dirname "$0")/lib.sh"

require_command docker
require_command curl
assert_disk_gate

deploy_root="$(deploy_dir)"
docker compose --env-file "$deploy_root/.env" -f "$deploy_root/compose.yml" ps
curl --fail --silent --show-error http://127.0.0.1:8510/health
printf '\n'
curl --fail --silent --show-error "${N8N_HEALTH_URL:-http://127.0.0.1:5678/healthz}"
printf '\n'
curl --fail --silent --show-error "${N8N_READINESS_URL:-http://127.0.0.1:5678/healthz/readiness}"
printf '\n'

if [ -n "${PUBLIC_OIL_URL:-}" ]; then
  status="$(curl --silent --output /dev/null --write-out '%{http_code}' "$PUBLIC_OIL_URL")"
  [ "$status" = "401" ] || {
    echo "ERROR: expected unauthenticated $PUBLIC_OIL_URL to return 401, got $status." >&2
    exit 1
  }
  echo "Public Basic Auth gate returned 401 as expected."
fi

echo "Runtime verification passed."
