#!/usr/bin/env bash
# llmc.sh - small launcher for the LiteLLM_CLI client
# Usage: ./llmc.sh [args...]    # forwards args to the llmc CLI

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Activate local venv if present
if [ -f "$SCRIPT_DIR/.venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  . "$SCRIPT_DIR/.venv/bin/activate"
fi

# Ensure src is on PYTHONPATH so the package is importable in-place
export PYTHONPATH="$SCRIPT_DIR/src${PYTHONPATH+:$PYTHONPATH}"

# Prefer python3 if available
PYBIN="$(command -v python3 || command -v python)"

exec "$PYBIN" -m llmc "$@"
