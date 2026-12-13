#!/usr/bin/env bash
set -euo pipefail
FLEXOR_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
FLEXOR_ENV="${FLEXOR_VENV:-${XDG_DATA_HOME:-$HOME/.local/share}/flexor_runtime/venv}"
FLEXOR_PYTHON_BIN="${FLEXOR_PYTHON:-$FLEXOR_ENV/bin/python}"
if [[ ! -x "$FLEXOR_PYTHON_BIN" ]]; then
  echo "Missing isolated Python at $FLEXOR_PYTHON_BIN. Run bash scripts/setup.sh or set FLEXOR_PYTHON." >&2
  exit 2
fi
cd -- "$FLEXOR_ROOT"
export PYTHONPATH="$FLEXOR_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1
exec "$FLEXOR_PYTHON_BIN" -m flexor_v1 "$@"
