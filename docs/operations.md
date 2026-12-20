# Operations (development stage)

## Local smoke test

```bash
python -m pip install .
python -m unittest discover -s tests -v
python -m osiris_autonomous_developer init
python -m osiris_autonomous_developer status
```

The default state directory is `~/.osiris-autonomous-developer`. Set `OSIRIS_AD_HOME` to choose another location.

## Launch preflight (fail-closed)

Run this before starting any deployment:

```bash
python -m pip install .
python -m unittest discover -s tests -v
python -m osiris_autonomous_developer doctor
```

The `doctor` command returns exit code 2 while autonomous launch blockers remain.
That is intentional: this repository currently has no sandboxed executor,
authenticated approval channel, or patch/PR pipeline. A successful preflight
therefore means only that the operator-mode foundation is internally
consistent; it does not authorize unattended execution. Keep
`OSIRIS_AUTONOMOUS_ENABLED=false` and the kill switch disabled.

## Kill switch

```bash
python -m osiris_autonomous_developer kill-switch off
python -m osiris_autonomous_developer kill-switch on
```

The current orchestrator only selects and reports a queued task. The state store now provides atomic owner-scoped leases, lease renewal, expiry recovery, persisted retry counts, and blocked-task handling. These primitives are exposed for operator/worker integration, A lease-bound staging worker can now materialize explicitly allowlisted text files and apply validated updates only inside a disposable temporary workspace. No background scheduler consumes tasks automatically; the system does not autonomously fetch GitHub source, execute project tests, write to the checkout, or create pull requests.

## Deployment warning

Do not deploy this prototype as an unattended developer yet. Before enabling unattended work, implement and review scoped GitHub access, protected-path filtering before reads, isolated test workers, durable approval records, secret handling, resource limits, and alerting. Keep production credentials and device permissions out of the worker.


## Scoped read-only GitHub source access

The source reader is deny-first and fetches only exact paths listed in
`OSIRIS_ALLOWED_SOURCE_PATHS`. It never lists repository trees or downloads
archives. Configure all of the following before constructing it:

- `OSIRIS_TARGET_REPOSITORY`: explicit `owner/repository`.
- `OSIRIS_TARGET_REF`: explicit branch or commit (defaults to `main`).
- `OSIRIS_ALLOWED_SOURCE_PATHS`: comma-separated exact file paths; empty is an error.
- `OSIRIS_GITHUB_TOKEN`: least-privilege token supplied through the runtime secret manager.

Protected paths are rejected even if a caller attempts to include them in the
allowlist. In particular, `.osiris_data` is never an eligible path. Do not
configure a broad allowlist or use this reader to inspect the protected OSIRIS
repository data. The tests use a mocked HTTP response and do not access OSIRIS.

## Current launch readiness

Implemented: persistent SQLite task state, append-only hash-linked audit events
with integrity verification, conservative runtime configuration, kill switch,
exact-file allowlisted GitHub reader, and unit tests for the deny-first boundary.

Not implemented: a sandboxed patch executor, approved test runner,
authenticated approval channel, PR publishing, background scheduler/worker,
monitoring, or cloud secret provisioning. Gemini planning is available as a
manual CLI operation, but is not wired to autonomous task execution. Keep
autonomous execution disabled until these are implemented and independently
verified.


## Human approval ledger

Approval requests and decisions are stored in SQLite and appended to the hash-linked
audit log. A decision is one-time: only a pending request can be approved or rejected.

```bash
python -m osiris_autonomous_developer approval request A-100 architecture_change --details '{"scope":"review"}'
python -m osiris_autonomous_developer approval list --status pending
python -m osiris_autonomous_developer approval decide A-100 approve --by operator --note "Reviewed"
```

The ledger records operator-supplied identity text; it is not an authentication
system. Production deployment must connect this to authenticated operator
identity and a secure approval channel before relying on approvals for access.


## Gemini text provider

The bounded Gemini adapter is configured with:

- `OSIRIS_AI_PROVIDER=gemini`
- `OSIRIS_AI_MODEL=gemini-2.5-flash` (default)
- `GEMINI_API_KEY` supplied only through a deployment secret manager
- Optional `OSIRIS_AI_TIMEOUT` and `OSIRIS_AI_MAX_OUTPUT_CHARS`

The adapter accepts text prompts and returns bounded text only. It does not parse
model output as shell commands, apply patches, or execute code. HTTP errors are
sanitized so provider response bodies and key-bearing URLs are not copied into
audit output. HTTP 429 is reported as a quota/rate-limit condition.

The provider adapter is a building block, not a complete AI task planner. It
has mocked unit tests; a live API key and quota are required for an actual call.


## Task lease operator controls

Leases are currently low-level worker primitives, not an autonomous executor.
The kill switch must be enabled before a lease can be claimed.

```bash
python -m osiris_autonomous_developer lease claim --owner worker-1 --seconds 300 --max-attempts 3
python -m osiris_autonomous_developer lease renew TASK-ID --owner worker-1 --fencing-token TOKEN --seconds 300
python -m osiris_autonomous_developer lease finish TASK-ID completed --owner worker-1 --fencing-token TOKEN --note "Verified by worker"
```

A worker must renew its lease before expiry and finish only with its own active
lease. Each claim receives a monotonically increasing fencing token. Renew, finish,
and the worker guard require the exact token as well as owner and live lease.
A reclaimed task receives a higher token, so stale workers cannot renew, finish,
or pass the store guard for the newer lease. External resources must also store
and reject older tokens to enforce fencing at their own side-effect boundary. An expired
task is requeued; once its persisted attempt budget is exhausted it becomes
blocked for operator review. Do not mark tasks completed without recorded
verification evidence.

The kill switch is enforced inside SQLite `BEGIN IMMEDIATE` transactions
when claiming, renewing, and finishing leases, not only in the CLI. Direct API
calls cannot renew or finish a lease while the switch is disabled. Regression
tests cover the disabled-switch renewal path and atomic finish conditions.


## Worker side-effect guard

A worker must call `StateStore.assert_active_lease(task_id, owner, fencing_token)`
immediately before each side effect. The guard checks the current kill switch,
owner, exact lease generation, and expiry. A stale worker cannot pass the guard
after a newer lease is issued. This store-level token does not by itself fence
external systems: a filesystem or remote API must enforce the token atomically
at its own write boundary. No worker currently invokes this guard automatically.

## Disposable worker staging (development-only)

`LeaseBoundWorker` claims one task with a kill-switch-protected lease,
materializes explicitly allowlisted UTF-8 files into a fresh temporary
workspace, validates proposed updates, and checks the owner plus fencing token
before every staged file write. A rejected proposal attempts to return the task
to the queue through the same guarded lease API. Close the returned `StagedTask`
to remove its temporary workspace.

This is a disposable workspace, not a hardened OS/container sandbox. It does
not execute tests or model-generated commands, write to the checkout, fetch
source from GitHub, create branches, or open PRs. Do not feed it unrestricted
repository content. Production execution still requires an OS-level sandbox,
approved test-command profiles, authenticated approvals, and a reviewed
GitHub write pipeline.