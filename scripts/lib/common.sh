#!/usr/bin/env bash
# Shared argument validation and Vercel CLI helpers for CS2 Sandbox scripts.

TEAM="${VERCEL_TEAM:-}"
PROJECT="${VERCEL_PROJECT:-}"
SANDBOX_NAME="${SANDBOX_NAME:-cs2-relay-test}"
SCOPE_ARGS=()
VERCEL_CMD=()

die() {
  printf 'Error: %s\n' "$1" >&2
  exit 1
}

require_value() {
  local flag="$1"
  local remaining="$2"
  if [[ "$remaining" -lt 2 ]]; then
    die "Missing value for ${flag}."
  fi
}

validate_common_args() {
  if [[ -z "$TEAM" ]]; then
    die "Pass --team <team> or set VERCEL_TEAM."
  fi
  if [[ -z "$PROJECT" ]]; then
    die "Pass --project <project> or set VERCEL_PROJECT."
  fi
  if [[ -z "$SANDBOX_NAME" ]]; then
    die "Pass a non-empty value for --sandbox."
  fi
  SCOPE_ARGS=(--scope "$TEAM" --project "$PROJECT")
}

init_vercel_cmd() {
  local raw="${VERCEL_BIN:-vercel}"
  read -r -a VERCEL_CMD <<< "$raw"
  if [[ "${#VERCEL_CMD[@]}" -eq 0 ]]; then
    die "VERCEL_BIN is empty."
  fi
  if ! command -v "${VERCEL_CMD[0]}" >/dev/null 2>&1; then
    die "Command not found: ${VERCEL_CMD[0]}. Install Vercel CLI with 'npm i -g vercel@latest'."
  fi
  if ! "${VERCEL_CMD[@]}" drives --help >/dev/null 2>&1; then
    die "The installed Vercel CLI does not support 'vercel drives'. Update it with 'npm i -g vercel@latest' (tested with 68.6.0)."
  fi
}

read_steam_token() {
  local token_file="$1"
  if [[ -z "$token_file" ]]; then
    die "Pass --token-file <path> or set STEAM_TOKEN_FILE."
  fi
  if [[ ! -f "$token_file" || ! -r "$token_file" ]]; then
    die "Cannot read token file: ${token_file}"
  fi

  local token
  token=$(LC_ALL=C awk 'NR == 1 { sub(/\r$/, ""); print }' "$token_file")
  if [[ ! "$token" =~ ^[[:xdigit:]]{32}$ ]]; then
    die "Token file must contain a 32-character hexadecimal Steam token on line 1."
  fi
  printf '%s' "$token"
}
