#!/usr/bin/env sh
set -eu
. "$(dirname "$0")/lib.sh"

require_command docker
deploy_root="$(deploy_dir)"

docker compose --env-file "$deploy_root/.env" -f "$deploy_root/compose.yml" stop

if [ -n "${RESTORE_CADDY_FROM:-}" ]; then
  [ -f "$RESTORE_CADDY_FROM" ] || {
    echo "ERROR: RESTORE_CADDY_FROM is not a file." >&2
    exit 1
  }
  caddyfile="${CADDYFILE_PATH:-/etc/caddy/Caddyfile}"
  cp -a "$caddyfile" "$caddyfile.before-oil-agent-rollback-$(date -u +%Y%m%dT%H%M%SZ)"
  cp -a "$RESTORE_CADDY_FROM" "$caddyfile"
  caddy validate --config "$caddyfile"
  systemctl reload caddy
fi

echo "Oil Agent service stopped. No database rows, images, volumes, files, or workflows were deleted."
