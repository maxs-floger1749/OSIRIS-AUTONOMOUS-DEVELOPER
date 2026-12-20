# Operations (development stage)

## Local smoke test

```bash
python -m pip install .
python -m unittest discover -s tests -v
python -m osiris_autonomous_developer init
python -m osiris_autonomous_developer status
```

The default state directory is `~/.osiris-autonomous-developer`. Set `OSIRIS_AD_HOME` to choose another location.

## Kill switch

```bash
python -m osiris_autonomous_developer kill-switch off
python -m osiris_autonomous_developer kill-switch on
```

The current orchestrator only selects and reports a queued task. It does not access GitHub, invoke an AI model, modify source code, run project commands, or create pull requests.

## Deployment warning

Do not deploy this prototype as an unattended developer yet. Before enabling unattended work, implement and review scoped GitHub access, protected-path filtering before reads, isolated test workers, durable approval records, secret handling, resource limits, and alerting. Keep production credentials and device permissions out of the worker.
