#!/usr/bin/env bash
set -euo pipefail
umask 077
root="$HOME/BioLib-state"
cd "$root/publish"
export GIT_SSH_COMMAND="ssh -i $PWD/status_key -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=15 -o UserKnownHostsFile=$PWD/hosts -o StrictHostKeyChecking=yes"
remote=git@github.com:ForrestGump618/BioLib.git
branch=public-feed
if [ ! -d feed/.git ]; then
  git init -q -b "$branch" feed
fi
cd feed
test "$(git branch --show-current)" = "$branch"
python3 "$root/upstream/scripts/public_feed.py" "$root/biolib.sqlite3" feed.json
git add -- feed.json
git -c user.name=BioLib -c user.email=biolib@users.noreply.github.com commit -qm 'Refresh public bibliography and service summary' -- feed.json
git push "$remote" "HEAD:refs/heads/$branch"
