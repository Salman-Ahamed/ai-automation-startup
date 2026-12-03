#!/usr/bin/env bash
# Daily run for macOS / Linux: opens the SSH tunnel, runs the collector, closes the tunnel.
# Needs VPS_SSH=user@your-vps-ip in collector/.env and SSH key login (installation guide, B7).
set -euo pipefail
cd "$(dirname "$0")"

VPS_SSH="$(grep -E '^VPS_SSH=' .env | head -n 1 | cut -d= -f2- | tr -d "\"' " || true)"
if [ -z "$VPS_SSH" ]; then
  echo "VPS_SSH is missing in collector/.env" >&2
  exit 1
fi

ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
  -L 5678:127.0.0.1:5678 "$VPS_SSH" &
TUNNEL_PID=$!
trap 'kill "$TUNNEL_PID" 2>/dev/null || true' EXIT
sleep 5

.venv/bin/python collect.py "$@"
