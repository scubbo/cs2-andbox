#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LIB_DIR="${SCRIPT_DIR}/lib"
# shellcheck source=scripts/lib/common.sh
source "${LIB_DIR}/common.sh"

usage() {
  cat <<'EOF'
Usage: install-cs2.sh --team <team> --project <project> [options]

Install 32-bit Steam libraries, SteamCMD, and CS2 (app 730) onto /mnt/cs2,
then apply the Steam Datagram Relay settings to gameinfo_branchspecific.gi.
Run this script again after a CS2 update.

Required options:
  --team, --scope <team>   Vercel team slug or ID (or set VERCEL_TEAM)
  --project <project>      Vercel project name or ID (or set VERCEL_PROJECT)

Optional flags:
  --sandbox <name>         Sandbox name (default: cs2-relay-test)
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

printf 'Starting CS2 installation on Sandbox %s (first install downloads about 71 GB)...\n' "$SANDBOX_NAME"
installer=$("${VERCEL_CMD[@]}" sandbox exec "${SCOPE_ARGS[@]}" --detach "$SANDBOX_NAME" -- bash -c '
  set -euo pipefail
  sudo apt-get -qq update
  sudo env DEBIAN_FRONTEND=noninteractive apt-get -qq -y install lib32gcc-s1 lib32stdc++6
  mkdir -p "$HOME/steamcmd" /mnt/cs2/server
  if [[ ! -x "$HOME/steamcmd/steamcmd.sh" ]]; then
    curl -fsSL https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz |
      tar -xz -C "$HOME/steamcmd"
  fi
  cd "$HOME/steamcmd"
  ./steamcmd.sh +force_install_dir /mnt/cs2/server +login anonymous +app_update 730 +quit
  test -x /mnt/cs2/server/game/cs2.sh
  mkdir -p "$HOME/.steam/sdk64"
  if [[ ! -e "$HOME/.steam/sdk64/steamclient.so" ]]; then
    ln -s "$HOME/steamcmd/linux64/steamclient.so" "$HOME/.steam/sdk64/steamclient.so"
  fi
  test -r "$HOME/.steam/sdk64/steamclient.so"
')

printf 'Installer command ID: %s\n' "$installer"
"${VERCEL_CMD[@]}" sandbox commands logs "${SCOPE_ARGS[@]}" "$SANDBOX_NAME" "$installer" || true

status_output=$("${VERCEL_CMD[@]}" sandbox commands get "${SCOPE_ARGS[@]}" "$SANDBOX_NAME" "$installer" 2>&1)
printf '%s\n' "$status_output"
if [[ "$status_output" != *"exited (0)"* ]]; then
  die "Installer command ${installer} did not finish with exit code 0. Reattach logs with: ${VERCEL_CMD[*]} sandbox commands logs ${SCOPE_ARGS[*]} ${SANDBOX_NAME} ${installer}"
fi

printf 'Applying Steam Datagram Relay configuration...\n'
"${VERCEL_CMD[@]}" sandbox exec "${SCOPE_ARGS[@]}" \
  --workdir /mnt/cs2/server/game/csgo \
  --stdin "$SANDBOX_NAME" \
  -- python3 - < "${LIB_DIR}/configure_relay.py"

printf '\nCS2 installation and relay configuration complete.\n'
printf 'Next step: ./scripts/start-server.sh --team %s --project %s --sandbox %s --token-file /path/to/steam-token\n' \
  "$TEAM" "$PROJECT" "$SANDBOX_NAME"
