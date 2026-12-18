#!/usr/bin/env bash
# Install the two user services on the ub host without opening a public port.
set -euo pipefail
repo="${BIOLIB_PROJECT:-$HOME/BioLib}"
unit_dir="$HOME/.config/systemd/user"
mkdir -p "$unit_dir" "$HOME/BioLib-state"
install -m 0644 "$repo/deploy/biolib-api.service" "$unit_dir/biolib-api.service"
install -m 0644 "$repo/deploy/biolib-worker.service" "$unit_dir/biolib-worker.service"
systemctl --user daemon-reload
systemctl --user enable --now biolib-api.service biolib-worker.service
systemctl --user --no-pager --full status biolib-api.service biolib-worker.service | sed -n '1,28p'
