#!/usr/bin/env sh
set -eu

deploy_dir() {
  CDPATH= cd -- "$(dirname -- "$0")/.." && pwd
}

require_command() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "ERROR: missing required command: $1" >&2
    exit 1
  }
}

assert_disk_gate() {
  disk_line="$(df -Pk / | awk 'NR == 2 {print $4 " " $5}')"
  free_kb="$(printf '%s' "$disk_line" | awk '{print $1}')"
  used_pct="$(printf '%s' "$disk_line" | awk '{gsub(/%/, "", $2); print $2}')"
  min_free_kb=10485760

  if [ "$free_kb" -lt "$min_free_kb" ] || [ "$used_pct" -ge 88 ]; then
    echo "BLOCKED: disk safety gate failed (free=${free_kb}KB, used=${used_pct}%)." >&2
    echo "Required: at least 10 GiB free and less than 88% used. No cleanup was attempted." >&2
    exit 2
  fi

  echo "Disk gate passed: free=${free_kb}KB, used=${used_pct}%."
}

assert_env_ready() {
  env_file="$(deploy_dir)/.env"
  [ -f "$env_file" ] || {
    echo "ERROR: copy .env.example to $env_file and fill it first." >&2
    exit 1
  }
  if grep -Eq 'CHANGE_ME|development-only-token' "$env_file"; then
    echo "ERROR: $env_file still contains a placeholder or development token." >&2
    exit 1
  fi
  mode="$(stat -c '%a' "$env_file" 2>/dev/null || true)"
  case "$mode" in
    600|400) ;;
    *) echo "ERROR: $env_file must be chmod 600 (or 400); current mode: ${mode:-unknown}." >&2; exit 1 ;;
  esac
}
