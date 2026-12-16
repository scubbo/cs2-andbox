#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB_DIR="${SCRIPT_DIR}/lib"
# shellcheck source=scripts/lib/common.sh
source "${LIB_DIR}/common.sh"

SHOW_PASSWORD=1

usage() {
  cat <<'EOF'
Usage: connection-info.sh --team <team> --project <project> [options]

Query the running CS2 server in a Vercel Sandbox and print the CS2 console
commands needed to join it over Steam Datagram Relay.

Required options:
  --team, --scope <team>   Vercel team slug or ID (or set VERCEL_TEAM)
  --project <project>      Vercel project name or ID (or set VERCEL_PROJECT)

Optional flags:
  --sandbox <name>         Sandbox name (default: cs2-relay-test)
  --no-password            Omit the password command (useful when screen sharing)
  -h, --help               Show this help text
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --team|--scope)
      require_value "$1" "$#"
      TEAM="$2"
      shift 2
      ;;
    --project)
      require_value "$1" "$#"
      PROJECT="$2"
      shift 2
      ;;
    --sandbox)
      require_value "$1" "$#"
      SANDBOX_NAME="$2"
      shift 2
      ;;
    --no-password)
      SHOW_PASSWORD=0
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "Unknown option: $1. Run with --help to see supported options."
      ;;
  esac
done

validate_common_args
init_vercel_cmd

query_output=$("${VERCEL_CMD[@]}" sandbox exec "${SCOPE_ARGS[@]}" --stdin "$SANDBOX_NAME" -- python3 - < "${LIB_DIR}/query_server.py")

map_line=""
version_line=""
connect_line=""

while IFS= read -r line; do
  case "$line" in
    "Map: "*) map_line="$line" ;;
    "Version: "*) version_line="$line" ;;
    "connect "*) connect_line="$line" ;;
  esac
done <<< "$query_output"

if [[ -z "$connect_line" ]]; then
  printf '%s\n' "$query_output" >&2
  die "Could not read the server connect command."
fi

[[ -n "$map_line" ]] && printf '%s\n' "$map_line"
[[ -n "$version_line" ]] && printf '%s\n' "$version_line"

if [[ "$SHOW_PASSWORD" -eq 1 ]]; then
  if ! command -v python3 >/dev/null 2>&1; then
    die "python3 is required to read the join password. Install Python 3 or pass --no-password."
  fi
  cfg_content=$("${VERCEL_CMD[@]}" sandbox read "${SCOPE_ARGS[@]}" "$SANDBOX_NAME" /mnt/cs2/server/game/csgo/cfg/relay_test.cfg)
  join_password=$(printf '%s\n' "$cfg_content" | python3 "${LIB_DIR}/parse_password.py")
  printf '\nIn the CS2 developer console, run:\n'
  printf 'password "%s"\n' "$join_password"
  printf '%s\n' "$connect_line"
else
  printf '\nIn the CS2 developer console, run:\n'
  printf '%s\n' "$connect_line"
fi
