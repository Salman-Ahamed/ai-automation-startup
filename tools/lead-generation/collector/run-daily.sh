#!/usr/bin/env bash
# Daily run for macOS / Linux: collect new leads, then classify them with the local AI.
# No SSH tunnel is needed: both scripts talk to n8n through its HTTPS domain,
# and classify.py talks to Ollama on this computer.
set -uo pipefail
cd "$(dirname "$0")"

.venv/bin/python collect.py "$@" || echo "collect.py failed; classifying what is already queued" >&2
.venv/bin/python classify.py
