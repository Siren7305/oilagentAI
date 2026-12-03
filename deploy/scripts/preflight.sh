#!/usr/bin/env sh
set -eu
. "$(dirname "$0")/lib.sh"

require_command docker
require_command awk
require_command grep
docker compose version >/dev/null
assert_disk_gate
assert_env_ready

docker network inspect n8n-stack_n8n_private >/dev/null 2>&1 || {
  echo "ERROR: external Docker network n8n-stack_n8n_private was not found." >&2
  exit 1
}

deploy_root="$(deploy_dir)"
docker compose --env-file "$deploy_root/.env" -f "$deploy_root/compose.yml" config --quiet

echo "Preflight passed. No containers, workflows, databases, or proxy files were changed."
