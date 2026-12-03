#!/usr/bin/env sh
set -eu
. "$(dirname "$0")/lib.sh"

require_command docker
require_command curl
assert_disk_gate

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_root="${BACKUP_ROOT:-/opt/oil-agent-backups}/$stamp"
caddyfile="${CADDYFILE_PATH:-/etc/caddy/Caddyfile}"
n8n_container="${N8N_CONTAINER:-n8n}"
mkdir -p "$backup_root"

if [ -f "$caddyfile" ]; then
  cp -a "$caddyfile" "$backup_root/Caddyfile.before-oil-agent"
else
  echo "WARN: Caddyfile not found at $caddyfile; proxy backup skipped." >&2
fi

docker ps --no-trunc > "$backup_root/docker-ps.before.txt"
docker inspect "$n8n_container" > "$backup_root/n8n-container.before.json"
curl --fail --silent --show-error "${N8N_HEALTH_URL:-http://127.0.0.1:5678/healthz}" > "$backup_root/n8n-health.before.json"

workflow_dir="/home/node/.n8n/oil-agent-workflow-backups/$stamp"
if [ -n "${OIL_WORKFLOW_IDS:-}" ]; then
  docker exec "$n8n_container" mkdir -p "$workflow_dir"
  old_ifs="$IFS"
  IFS=','
  for workflow_id in $OIL_WORKFLOW_IDS; do
    IFS="$old_ifs"
    case "$workflow_id" in
      *[!A-Za-z0-9_-]*|'') echo "ERROR: unsafe workflow id: $workflow_id" >&2; exit 1 ;;
    esac
    docker exec "$n8n_container" n8n export:workflow --id="$workflow_id" --output="$workflow_dir/$workflow_id.json"
    IFS=','
  done
  IFS="$old_ifs"
else
  echo "INFO: OIL_WORKFLOW_IDS is empty; no live oil workflow exists to export yet."
fi

printf '%s\n' "$backup_root" > "$backup_root/BACKUP_COMPLETE"
echo "Backup complete: $backup_root"
