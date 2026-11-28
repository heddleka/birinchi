# Contributing to BIRINCHI

Thanks for helping improve a local-first assistant. Please keep contributions focused,
tested and security-conscious.

## Development setup

```bash
./install.sh
.venv/bin/python -m pytest
```

Use Python 3.11+ with type hints and docstrings. Keep modules independent: a computer tool
must not import UI code, and the brain must never execute raw text.

## Ground rules

1. Every new computer operation must be a separate tool in `computer/` or `skills/`, registered
   through `core/tooling.py` and validated by `core/security.py`.
2. Destructive operations must be recoverable where possible and require confirmation.
3. No paid APIs, no telemetry, no microphone uploads.
4. Add tests with mocked hardware for any new feature.
5. Update the relevant document in `docs/` when behavior or configuration changes.

## Commit and PR style

- `feat: ...`, `fix: ...`, `docs: ...`, `test: ...`, `refactor: ...`
- Explain what was tested and on which OS/hardware.
- Do not commit `.venv`, model weights, databases, `.env` files or personal data.

## Reporting issues

Include `./run.sh diagnose` output (redact paths/usernames if needed), OS version, Python
version, Ollama status and a reproduction sequence.
