#!/usr/bin/env bash
set -euo pipefail

HOST="${HOST:-107.173.223.175}"
PORT="${PORT:-22}"
USER="${USER:-root}"
KEY_PATH="${KEY_PATH:-./deploy_keys/sliceguard_deploy_key}"

TARBALL_PATH="${TARBALL_PATH:-./sliceguard-deploy.tar.gz}"
REMOTE_TARBALL="${REMOTE_TARBALL:-/opt/sliceguard-deploy.tar.gz}"
REMOTE_DIR="${REMOTE_DIR:-/opt/sliceguard}"

if [[ ! -f "$KEY_PATH" ]]; then
  echo "Missing KEY_PATH: $KEY_PATH" >&2
  exit 1
fi

if [[ ! -f "$TARBALL_PATH" ]]; then
  echo "Missing TARBALL_PATH: $TARBALL_PATH" >&2
  exit 1
fi

SSH_BASE=(
  ssh
  -i "$KEY_PATH"
  -p "$PORT"
  -o BatchMode=yes
  -o StrictHostKeyChecking=accept-new
  "${USER}@${HOST}"
)

SCP_BASE=(
  scp
  -i "$KEY_PATH"
  -P "$PORT"
  -o BatchMode=yes
  -o StrictHostKeyChecking=accept-new
)

"${SSH_BASE[@]}" "echo ok" >/dev/null

"${SCP_BASE[@]}" "$TARBALL_PATH" "${USER}@${HOST}:${REMOTE_TARBALL}"

"${SSH_BASE[@]}" "mkdir -p '$REMOTE_DIR' && tar xzf '$REMOTE_TARBALL' -C '$REMOTE_DIR' && bash '$REMOTE_DIR/deploy.sh'"

"${SSH_BASE[@]}" "cd '$REMOTE_DIR' && docker-compose -f docker-compose.prod.yml ps"
