#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

TOKEN_FILE="${STEAM_TOKEN_FILE:-}"
MAP_NAME="${CS2_MAP:-de_dust2}"
GAME_TYPE="${CS2_GAME_TYPE:-0}"
GAME_MODE="${CS2_GAME_MODE:-1}"
FOLLOW_LOGS=1

usage() {
  cat <<'EOF'
Usage: start-server.sh --team <team> --project <project> --token-file <path> [options]

Start (or restart) the dedicated CS2 server in a Vercel Sandbox with Steam
Datagram Relay enabled. Passing a stopped Sandbox resumes it automatically.

Required options:
  --team, --scope <team>   Vercel team slug or ID (or set VERCEL_TEAM)
  --project <project>      Vercel project name or ID (or set VERCEL_PROJECT)
  --token-file <path>      File holding your 32-hex Steam GSLT on line 1 (or set STEAM_TOKEN_FILE)

Optional flags:
  --sandbox <name>         Sandbox name (default: cs2-relay-test)
  --map <map>              Starting map (default: de_dust2)
  --game-type <number>     CS2 game_type value (default: 0)
  --game-mode <number>     CS2 game_mode value (default: 1)
  --no-follow              Print the launcher command ID and exit without tailing logs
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
    --token-file)
      require_value "$1" "$#"
      TOKEN_FILE="$2"
      shift 2
      ;;
    --sandbox)
      require_value "$1" "$#"
      SANDBOX_NAME="$2"
      shift 2
      ;;
    --map)
      require_value "$1" "$#"
      MAP_NAME="$2"
      shift 2
      ;;
    --game-type)
      require_value "$1" "$#"
      GAME_TYPE="$2"
      shift 2
      ;;
    --game-mode)
      require_value "$1" "$#"
      GAME_MODE="$2"
      shift 2
      ;;
    --no-follow)
      FOLLOW_LOGS=0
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
game_token="$(read_steam_token "$TOKEN_FILE")"

if [[ ! "$MAP_NAME" =~ ^[A-Za-z0-9_/-]+$ ]]; then
  die "--map contains invalid characters."
fi
if [[ ! "$GAME_TYPE" =~ ^[0-9]+$ ]]; then
  die "--game-type must be a non-negative integer."
fi
if [[ ! "$GAME_MODE" =~ ^[0-9]+$ ]]; then
  die "--game-mode must be a non-negative integer."
fi

init_vercel_cmd

launcher=$("${VERCEL_CMD[@]}" sandbox exec "${SCOPE_ARGS[@]}" \
  --detach \
  --stdin \
  --env "CS2_MAP=${MAP_NAME}" \
  --env "CS2_GAME_TYPE=${GAME_TYPE}" \
  --env "CS2_GAME_MODE=${GAME_MODE}" \
  "$SANDBOX_NAME" -- bash -c '
  set -euo pipefail
  # Read the Steam login token from stdin so it never appears in Vercel CLI arguments.
  IFS= read -r -t 120 game_token
  [[ "$game_token" =~ ^[[:xdigit:]]{32}$ ]]

  if [[ ! -x /mnt/cs2/server/game/cs2.sh ]]; then
    echo "CS2 is not installed in /mnt/cs2/server/game. Run scripts/install-cs2.sh first." >&2
    exit 1
  fi
  cd /mnt/cs2/server/game

  # The game process can outlive its launcher. Stop only this copy of CS2.
  for pid in $(pgrep -x cs2 || true); do
    [[ /proc/$pid/exe -ef bin/linuxsteamrt64/cs2 ]] || continue
    kill -TERM "$pid"
    timeout 15s tail --pid="$pid" -f /dev/null || {
      echo "CS2 did not stop within 15 seconds." >&2
      exit 1
    }
  done

  # Leave other services alone if one still holds the game port.
  sockets=$(ss -H -aun "sport = :27015")
  if [[ -n "$sockets" ]]; then
    echo "UDP port 27015 is busy. CS2 did not start." >&2
    exit 1
  fi

  # Generate a private join password once and preserve it across restarts.
  cfg=csgo/cfg/relay_test.cfg
  if [[ -s "$cfg" ]]; then
    chmod 600 "$cfg"
  else
    join_password=$(openssl rand -hex 12)
    install -m 600 /dev/null "$cfg"
    printf "sv_lan 0\nsv_password \"%s\"\n" "$join_password" > "$cfg"
  fi

  # Keep credentials out of streamed logs.
  stdbuf -oL -eL ./cs2.sh -dedicated -console +sv_setsteamaccount "$game_token" \
    +game_type "$CS2_GAME_TYPE" +game_mode "$CS2_GAME_MODE" +map "$CS2_MAP" +exec relay_test.cfg </dev/null 2>&1 |
    sed -uE "/token|sv_setsteamaccount|sv_password|[[:xdigit:]]{32}/Id"
')

printf '%s\n' "$game_token" |
  "${VERCEL_CMD[@]}" sandbox commands write "${SCOPE_ARGS[@]}" "$SANDBOX_NAME" "$launcher"

printf 'Server command ID: %s\n' "$launcher"
printf 'Wait for AuthStatus OK, SDR avail=OK, and ss_active.\n'

if [[ "$FOLLOW_LOGS" -eq 1 ]]; then
  printf 'Streaming server logs. Press Ctrl+C to disconnect without stopping CS2.\n\n'
  "${VERCEL_CMD[@]}" sandbox commands logs "${SCOPE_ARGS[@]}" "$SANDBOX_NAME" "$launcher"
fi
