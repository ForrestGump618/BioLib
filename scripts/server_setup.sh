#!/usr/bin/env bash
# Provision the reproducible BioLib Linux worker host.
# Usage: BIOLIB_PROJECT=$HOME/BioLib bash scripts/server_setup.sh
# Optional: HTTP_PROXY / HTTPS_PROXY are honoured by curl, uv, git and Lake.
set -euo pipefail

repo="${BIOLIB_PROJECT:-$HOME/BioLib}"
cd "$repo"

log() { printf '[%s] %s\n' "$(date -Is)" "$*"; }

if ! command -v elan >/dev/null 2>&1 && [ ! -x "$HOME/.elan/bin/elan" ]; then
  log "installing elan"
  curl -sSfL https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh \
    | sh -s -- -y --default-toolchain none
fi
export PATH="$HOME/.elan/bin:$PATH"
log "elan: $(elan --version 2>&1 | head -n 1)"

log "installing Python service dependencies"
if [ -x "$HOME/.local/bin/uv" ]; then
  "$HOME/.local/bin/uv" venv .venv-server --python python3
  "$HOME/.local/bin/uv" pip install --python .venv-server/bin/python \
    'pydantic>=2.7,<3' 'z3-solver>=4.13' 'fastapi>=0.115,<1' 'uvicorn>=0.30,<1' 'httpx>=0.27,<1' 'pytest>=8.0'
else
  python3 -m venv .venv-server
  .venv-server/bin/python -m pip install \
    'pydantic>=2.7,<3' 'z3-solver>=4.13' 'fastapi>=0.115,<1' 'uvicorn>=0.30,<1' 'httpx>=0.27,<1' 'pytest>=8.0'
fi

log "installing Lean toolchain $(cat lean-toolchain)"
elan toolchain install "$(cat lean-toolchain)"
log "resolving/restoring Lake dependencies"
lake update
lake exe cache get
log "building the machine-checked library"
lake build
log "DONE: $(lake --version 2>&1 | head -n 1)"
