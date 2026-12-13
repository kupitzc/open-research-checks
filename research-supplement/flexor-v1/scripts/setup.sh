#!/usr/bin/env bash
set -euo pipefail
FLEXOR_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
FLEXOR_ENV="${FLEXOR_VENV:-${XDG_DATA_HOME:-$HOME/.local/share}/flexor_runtime/venv}"
if [[ "$FLEXOR_ENV" == /mnt/* ]]; then
  echo 'Choose a Linux-filesystem FLEXOR_VENV; this setup does not create a Linux environment on a Windows mount.' >&2
  exit 2
fi
FLEXOR_UV_BIN="${FLEXOR_UV:-$(command -v uv || true)}"
if [[ -z "$FLEXOR_UV_BIN" ]]; then
  echo 'uv is required for this setup. Install it in your user tools directory using its official instructions, then rerun. No system install was attempted.' >&2
  exit 2
fi
if [[ ! -x "$FLEXOR_ENV/bin/python" ]]; then
  if [[ -e "$FLEXOR_ENV" ]]; then
    echo 'The chosen environment exists but has no usable Python; it was preserved. Select a new FLEXOR_VENV path.' >&2
    exit 2
  fi
  "$FLEXOR_UV_BIN" venv --python "${FLEXOR_PYTHON_VERSION:-3.14}" "$FLEXOR_ENV"
fi
"$FLEXOR_UV_BIN" pip install --python "$FLEXOR_ENV/bin/python" --requirement "$FLEXOR_ROOT/requirements.lock"
export FLEXOR_VENV="$FLEXOR_ENV"
exec bash "$FLEXOR_ROOT/scripts/flexor.sh" doctor
