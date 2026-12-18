#!/usr/bin/env bash
# BioLib server-side setup: Lean toolchain + Mathlib cache + first build.
set -uo pipefail
export https_proxy=http://127.0.0.1:7890
export http_proxy=http://127.0.0.1:7890

log() { printf '[%s] %s\n' "$(date -Is)" "$*"; }

if ! command -v elan >/dev/null 2>&1; then
  if [ -x "$HOME/.elan/bin/elan" ]; then
    :
  else
    log "installing elan"
    curl -sSf https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh \
      | sh -s -- -y --default-toolchain none
  fi
fi
export PATH="$HOME/.elan/bin:$PATH"
log "elan: $(elan --version 2>&1 | head -1)"

cd "$HOME/biolib" || { log "missing ~/biolib"; exit 1; }

log "installing toolchain"
elan toolchain install leanprover/lean4:v4.37.0

log "lake update"
lake update

log "mathlib cache get"
lake exe cache get

log "lake build"
lake build

log "DONE"
