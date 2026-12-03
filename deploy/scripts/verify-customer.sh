#!/usr/bin/env sh
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
deploy_dir=$(CDPATH= cd -- "$script_dir/.." && pwd)
compose_file="$deploy_dir/compose.customer.yml"
env_file="$deploy_dir/.env.customer"
require_running=0

usage() {
  echo "Usage: $0 [--env-file PATH] [--require-running]"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --env-file)
      [ "$#" -ge 2 ] || { usage >&2; exit 2; }
      env_file=$2
      shift 2
      ;;
    --require-running)
      require_running=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
done

case "$env_file" in
  /*) ;;
  *)
    env_dir=$(CDPATH= cd -- "$(dirname -- "$env_file")" && pwd)
    env_file="$env_dir/$(basename -- "$env_file")"
    ;;
esac

fail() {
  echo "[LOI] $*" >&2
  exit 1
}

ok() {
  echo "[OK] $*"
}

command -v docker >/dev/null 2>&1 || fail "Khong tim thay Docker trong PATH."
[ -f "$compose_file" ] || fail "Khong tim thay $compose_file"
[ -f "$env_file" ] || fail "Chua co $env_file. Hay sao chep .env.customer.example thanh .env.customer."
export OIL_CUSTOMER_ENV_FILE=$env_file

docker compose version >/dev/null 2>&1 || fail "Docker Compose plugin khong san sang."
ok "Docker Compose san sang"

if grep -Eq 'REPLACE_WITH_|CHANGE_ME' "$env_file"; then
  fail "Tep moi truong van con placeholder. Hay tao mat khau/token rieng truoc khi kiem tra."
fi

docker compose --env-file "$env_file" -f "$compose_file" config --quiet || fail "Compose config khong hop le."
ok "Compose config hop le"

docker info >/dev/null 2>&1 || fail "Docker daemon khong phan hoi."
ok "Docker daemon dang hoat dong"

running=$(docker compose --env-file "$env_file" -f "$compose_file" ps --status running --services)
if ! printf '%s\n' "$running" | grep -qx app || ! printf '%s\n' "$running" | grep -qx postgres; then
  if [ "$require_running" -eq 1 ]; then
    fail "app/postgres chua cung o trang thai running. Chay docker compose up -d truoc."
  fi
  echo "[CANH BAO] Kiem tra cau hinh dat; bo qua health runtime vi app/postgres chua chay. Dung --require-running de bat buoc kiem tra live." >&2
  exit 0
fi

docker compose --env-file "$env_file" -f "$compose_file" exec -T postgres sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >/dev/null || fail "PostgreSQL chua ready."
ok "PostgreSQL ready"

bind_host=$(sed -n 's/^OIL_BIND_HOST=//p' "$env_file" | tail -n 1)
port=$(sed -n 's/^OIL_HTTP_PORT=//p' "$env_file" | tail -n 1)
[ -n "$bind_host" ] || bind_host=127.0.0.1
[ "$bind_host" != "0.0.0.0" ] || bind_host=127.0.0.1
[ -n "$port" ] || port=8510

health=$(curl --fail --silent --show-error --max-time 10 "http://$bind_host:$port/health") || fail "Khong goi duoc health endpoint."
printf '%s' "$health" | grep -Eq '"status"[[:space:]]*:[[:space:]]*"ok"' || fail "Health endpoint khong tra ve status=ok."
printf '%s' "$health" | grep -Eq '"database"[[:space:]]*:[[:space:]]*"ok"' || fail "Health endpoint khong tra ve database=ok."
ok "Ung dung va ket noi database healthy"

echo "Xac minh goi customer hoan tat."
