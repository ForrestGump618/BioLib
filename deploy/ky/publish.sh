#!/usr/bin/env bash
set -euo pipefail
umask 077
root="$HOME/BioLib-state"
cd "$root/publish"
export GIT_SSH_COMMAND="ssh -i $PWD/status_key -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=8 -o ServerAliveCountMax=2 -o UserKnownHostsFile=$PWD/hosts -o StrictHostKeyChecking=yes"
remote=git@github.com:ForrestGump618/BioLib.git
alternate=ssh://git@ssh.github.com:443/ForrestGump618/BioLib.git
branch=public-feed
if [ ! -d feed/.git ]; then
  git init -q -b "$branch" feed
fi
cd feed
test "$(git branch --show-current)" = "$branch"
python3 "$root/upstream/scripts/public_feed.py" "$root/biolib.sqlite3" feed.json
git add -- feed.json
if ! git diff --cached --quiet -- feed.json; then
  git -c user.name=BioLib -c user.email=biolib@users.noreply.github.com commit -qm 'Refresh public bibliography and service summary' -- feed.json
fi
# Reuse this commit on retry. Keep all attempts inside the 120s unit timeout.
for endpoint in "$remote" "$alternate" "$remote"; do
  if timeout -k 2s 30s git push "$endpoint" "HEAD:refs/heads/$branch"; then
    exit 0
  fi
  echo "Feed push failed or timed out on $endpoint" >&2
  sleep 3
done
exit 1
