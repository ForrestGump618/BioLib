# Continuous service

The user services expect a checkout under ~/BioLib-state/upstream, its .venv-server,
a built Lean library, and a private sibling database ../biolib.sqlite3. Keep the
state directory mode 0700 and use umask 077. Keep user lingering enabled.
The API listens on localhost port 18787. Do not forward it to the public internet.

After installing the project dependencies and restoring the pinned Lake packages,
run the following from upstream.

```sh
export PATH="$HOME/.elan/bin:$PATH"
lake exe cache get
lake build
.venv-server/bin/python scripts/verify_source_theorems.py --db ../biolib.sqlite3 --report ../audit.json
install -m 644 deploy/ky/biolib-* ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now biolib-api biolib-worker biolib-publish.timer
curl -fsS http://127.0.0.1:18787/api/health
.venv-server/bin/python -m biolib.cli status --db ../biolib.sqlite3
journalctl --user -u biolib-worker -u biolib-publish -n 30
```

The publisher requires a separately provisioned repository deploy key in
../publish/status_key and pinned GitHub host keys in ../publish/hosts.
It pushes only feed.json to public-feed. Retain ../publish/feed and its Git
history across upgrades. Recover a missing checkout by cloning that branch.
Never force push. Stop publishing with systemctl --user disable --now
biolib-publish.timer and revoke the deploy key in GitHub settings if retired.

The feed refreshes every 15 minutes. Clients re-read the summary every five
minutes and label it stale after 35 minutes. Only recent bibliographic metadata
with a PMID and a configured public query are included. No candidate text or
review decisions are automatically promoted to the static release. Source
failures remain recorded. When the Rhea archive is unavailable the worker can
compare stored master equations and ChEBI participant sets with the official REST
table. A partial comparison does not refresh the directional records.

## Retrospective example

Run python scripts/replay_geo.py /path/to/cache /tmp/replay.json and compare
the JSON with docs/geo_replay.json. The script checks SHA-256 for GSE211244
sample quantifications, two submitted DESeq2 tables and the Ensembl 104 GTF.
It sums the mapped transcript TPM within each sample, then computes the log2
ratio of arithmetic means. The adjusted P values come from the authors.
The WT sign is computed from CLM-0004 and CLM-0001 only. Transferring those
relationships to HCT116 requires explicit assumptions. No automatic approval,
clinical inference, strict time-split evaluation or novelty claim follows.
