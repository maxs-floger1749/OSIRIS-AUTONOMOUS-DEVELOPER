# OSIRIS Autonomous Developer

A roadmap-driven autonomous engineering service for OSIRIS. It is designed to run in an isolated cloud worker, inspect explicitly allowed repository content, implement bounded tasks, run approved checks, and publish evidence-backed pull requests.

## Current status

**Bootstrap stage — architecture and policy foundation.** This repository does not yet clone OSIRIS, call an AI provider, execute project tests, create branches, or open pull requests. Those capabilities will be added behind explicit policy gates and tested independently.

## Design principles

- The master roadmap is authoritative. The agent cannot silently rewrite it.
- Work happens in disposable, isolated workspaces and non-protected branches.
- AI output is untrusted input. Model-generated shell commands are never executed directly.
- Test commands come from a reviewed allowlist, not from model output.
- Material changes require human approval; merging and production actions are never autonomous.
- Every task records inputs, changed paths, test evidence, approvals, and outcome.
- Restart-safe state and a kill switch are required before unattended operation.

## Security boundaries

- Never access, enumerate, copy, stage, upload, or modify `.osiris_data` or any path beneath it in the OSIRIS repository.
- Do not download or unpack OSIRIS-CORE archives. Metadata-only inspection requires a separately approved bounded scope.
- Do not access personal device data, cameras, microphones, location, or physical devices.
- No production deployment, database migration, secret rotation, PR merge, or destructive operation without explicit human authorization.
- GitHub credentials must be least-privilege and supplied as runtime secrets; never commit them.
- Use ephemeral containers with CPU, memory, time, network, and filesystem limits.

## Development

Requires Python 3.11+.

```bash
python -m unittest discover -s tests -v
```

See [architecture](docs/architecture.md), [roadmap](roadmap/MASTER_ROADMAP.md), and [approval rules](policies/approval_rules.json).
