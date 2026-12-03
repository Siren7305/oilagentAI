#!/usr/bin/env sh
set -eu
. "$(dirname "$0")/lib.sh"

script_dir="$(dirname "$0")"
deploy_root="$(deploy_dir)"
sh "$script_dir/preflight.sh"
sh "$script_dir/backup.sh"

docker compose --env-file "$deploy_root/.env" -f "$deploy_root/compose.yml" up -d --build --wait

echo "Oil Agent container is deployed on 127.0.0.1:8510."
echo "Caddy and n8n workflows are intentionally separate approval/import steps; see ../README.md."
