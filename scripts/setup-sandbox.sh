#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=scripts/lib/common.sh
source "${SCRIPT_DIR}/lib/common.sh"

DRIVE_NAME="${DRIVE_NAME:-cs2-steam}"
DRIVE_SIZE="${DRIVE_SIZE:-100GiB}"
REGION="${REGION:-iad1}"
VCPUS="${VCPUS:-2}"
TIMEOUT="${TIMEOUT:-4h}"

usage() {
  cat <<'EOF'
Usage: setup-sandbox.sh --team <team> --project <project> [options]

Create a persistent Vercel Drive and a Vercel Sandbox for CS2.

Required options:
  --team, --scope <team>   Vercel team slug or ID (or set VERCEL_TEAM)
  --project <project>      Vercel project name or ID (or set VERCEL_PROJECT)

Optional flags:
  --sandbox <name>         Sandbox name (default: cs2-relay-test)
  --drive <name>           Persistent Drive name (default: cs2-steam)
  --drive-size <size>      Persistent Drive max size (default: 100GiB)
  --region <region>        Vercel region for Drive and Sandbox (default: iad1)
  --vcpus <count>          Sandbox vCPU count (default: 2)
  --timeout <duration>     Sandbox session timeout (default: 4h)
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
    --drive)
      require_value "$1" "$#"
      DRIVE_NAME="$2"
      shift 2
      ;;
    --drive-size)
      require_value "$1" "$#"
      DRIVE_SIZE="$2"
      shift 2
      ;;
    --region)
      require_value "$1" "$#"
      REGION="$2"
      shift 2
      ;;
    --vcpus)
      require_value "$1" "$#"
      VCPUS="$2"
      shift 2
      ;;
    --timeout)
      require_value "$1" "$#"
      TIMEOUT="$2"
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
if [[ ! "$VCPUS" =~ ^[1-9][0-9]*$ ]]; then
  die "--vcpus must be a positive integer."
fi
if [[ -z "$DRIVE_NAME" ]]; then
  die "Pass a non-empty value for --drive."
fi

init_vercel_cmd

printf 'Preparing Drive %s (%s in %s)...\n' "$DRIVE_NAME" "$DRIVE_SIZE" "$REGION"
"${VERCEL_CMD[@]}" drives get-or-create "$DRIVE_NAME" \
  "${SCOPE_ARGS[@]}" \
  --region "$REGION" \
  --max-size "$DRIVE_SIZE"

printf 'Creating Sandbox %s (%s vCPUs, %s timeout, mounting %s at /mnt/cs2)...\n' \
  "$SANDBOX_NAME" "$VCPUS" "$TIMEOUT" "$DRIVE_NAME"
"${VERCEL_CMD[@]}" sandbox create "${SCOPE_ARGS[@]}" \
  --name "$SANDBOX_NAME" \
  --region "$REGION" \
  --vcpus "$VCPUS" \
  --timeout "$TIMEOUT" \
  --mount "${DRIVE_NAME}:/mnt/cs2"

printf '\nSandbox %s is ready.\n' "$SANDBOX_NAME"
printf 'Next step: ./scripts/install-cs2.sh --team %s --project %s --sandbox %s\n' \
  "$TEAM" "$PROJECT" "$SANDBOX_NAME"
