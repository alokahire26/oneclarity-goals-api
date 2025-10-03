#!/usr/bin/env bash
set -euo pipefail

# Load .env into current shell (portable-ish)
export $(grep -v '^#' .env | xargs -0 -I {} bash -c 'echo {}' 2>/dev/null || true) 2>/dev/null || true

python app.py
