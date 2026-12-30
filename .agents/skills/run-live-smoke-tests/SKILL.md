---
name: run-live-smoke-tests
description: Run live smoke tests and capture/replay workflows in ed-harness.
---

# Run Live Smoke Tests

See `docs/how-to/run_live_smoke_tests.md` and `docs/tutorials/quickstart_capture_and_replay.md`:

```bash
# Offline suite
.venv/bin/pytest -m "not smoke"

# Live smoke tests (requires running ed-telemetry)
ED_TELEMETRY_URL=http://localhost:8080 .venv/bin/pytest -m smoke -v

# Quick capture & export
.venv/bin/ed-harness capture --url http://localhost:8080 --out .local/captures/session.jsonl --max-events 25
.venv/bin/ed-harness export --source-dir .local/captures
```
