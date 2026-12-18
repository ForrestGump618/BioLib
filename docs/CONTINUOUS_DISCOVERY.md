# Continuous discovery operations

## Runtime topology

On the configured Linux worker host (`ub`, `/home/zqy/BioLib`):

- `.venv-server` contains Python service dependencies.
- `.lake` contains the built Mathlib/BioLib toolchain and artifacts.
- `~/BioLib-state/biolib.sqlite3` is the durable private workspace.
- `biolib-worker.service` runs `python -m biolib.cli worker` with Lean on `PATH`.
- `biolib-api.service` runs read-only Uvicorn on `127.0.0.1:8787`.
- Both are user units with linger enabled and `Restart=always`.

The static GitHub Pages frontend does not run inference. Its `web/data/snapshot.json` is captured by `biolib snapshot` from the running loopback API.

## Job kinds

| kind | work |
|---|---|
| `crawl` | one resumable page from a configured public query; dedupe papers; enqueue extraction for new/changed records |
| `extract_evidence` | conservative abstract-level relation extraction; private pending claims; triggers a discovery tick on new evidence |
| `theory_tick` | verify missing derived compositions; evaluate evidence-pattern candidates with Lean+Z3; rank and persist; no automatic publication |

Scheduled crawl queries default to a p53/MDM2 mechanism query on PubMed and an open-access Europe PMC query. Crossref connector is available and tested; the worker query table is the place to schedule it. No arbitrary user-supplied crawl query is accepted by the worker.

## Persistence and recovery

- Claiming uses a transaction and a lease (`lease_until`). Expired running jobs become pending again; exhausted jobs become failed. Attempts increment before work, and failure backoff is exponential.
- SIGTERM stops after the current blocking Lean invocation returns; systemd sends it on stop/restart.
- Knowledge is stored in SQLite; restarting a process does not erase cursors, queue, claims or theorem registry.
- Repeating a crawl page or theory tick uses dedupe keys/content hashes and does not duplicate knowledge.
- `--once` bootstraps and drains due jobs for deterministic local verification (with test doubles in unit tests; real host uses actual Lean and HTTP).

## Proof execution safety

- Jobs accept only generated template identifiers/payloads; no user scripts.
- `LeanRunner` writes one probe, invokes `lake env lean` with a timeout, deletes the local temp file, and rejects nonstandard axioms including `sorryAx`.
- `try_tactics` independently rechecks axiom whitelist; decision logic rechecks both necessity/refutation statuses.
- The worker environment runs as an unprivileged user with `NoNewPrivileges=true`, `PrivateTmp=true`, and `ProtectSystem=full`. The DB and repo remain writable as needed.
- There is no public job-enqueue, arbitrary HTTP fetch, file access or code-execution endpoint.

## Review workflow

1. Inspect a private candidate: `biolib status --db ...` shows counts; operator code/CLI can inspect `KnowledgeStore.get_candidate`.
2. Confirm every evidence dependency is public and valid, generated proof source exists, kernel axioms are whitelisted, and hypotheses/limitations are clear.
3. `biolib review --db ... --candidate cand-... --public --note 'reason'`.
4. Review adds an `AX-PRED-*` item in `biological_predictions`; only then `/api/candidates`, `/api/graph` expose it.
5. To retract from display, run with `--private`; the row is hidden from public API on next snapshot. (v0.1.0 adds no public write route.)

## Capturing the page snapshot

```bash
cd ~/BioLib
PYTHONPATH=src .venv-server/bin/python -m biolib.cli snapshot \
  --api-url http://127.0.0.1:8787 --out web/data/snapshot.json
```

The snapshot includes its source API URL, UTC fetch time, counts, all verified theorem metadata, axioms, approved candidates, public papers/claims, graph and sanitized activity. Copy it into the public checkout only after privacy/curation review; build and deploy Pages.

## Diagnostic commands

```bash
systemctl --user status biolib-worker.service biolib-api.service
journalctl --user -u biolib-worker.service -n 50 --no-pager
curl -sS http://127.0.0.1:8787/api/overview
PYTHONPATH=src .venv-server/bin/python -m biolib.cli status --db ~/BioLib-state/biolib.sqlite3
```

If the SSH forward is interrupted, reconnect it on the operator workstation; services on the worker host continue running because lingering is enabled.
