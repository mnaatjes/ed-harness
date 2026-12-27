---
title: "How to Run Live Smoke Tests (tests/smoke/)"
tags: ["how-to", "diataxis", "ed-harness", "smoke-tests", "ed-telemetry"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
---

# How to Run Live Smoke Tests (`tests/smoke/`)

## 1. Purpose

`tests/smoke/` verifies that `ed-harness` can connect to a **running `ed-telemetry` server**, authenticate, and ingest a small, bounded number of live events into `JsonlSinkAdapter` without errors.

## 2. Running the Smoke Suite

Start `ed-telemetry`, then run `pytest` with the `smoke` marker:

```bash
ED_TELEMETRY_URL=http://localhost:8080 uv run pytest -m smoke -v
```

If authentication is enabled on `ed-telemetry`, pass `ED_TELEMETRY_API_KEY`:

```bash
ED_TELEMETRY_URL=http://localhost:8080 ED_TELEMETRY_API_KEY=your-key uv run pytest -m smoke -v
```

If `ed-telemetry` is unreachable, the preflight check fails fast within 3 seconds with remediation guidance.

## 3. Offline CI Isolation

Default offline verification excludes smoke tests:

```bash
uv run pytest -m "not smoke"
```

## 4. What Belongs in `tests/smoke/`

* **Does belong:** Fast (<30s) live connectivity/auth preflight checks, bounded (`max_events=1..5`) live reads via `EdTelemetryHttpIngressAdapter`, and minimal end-to-end wiring into `tmp_path`.
* **Does NOT belong:** Hardcoded local IPs or API keys, exhaustive schema/reducer checks (`tests/replay/`), multi-minute captures, or writes to `.local/`.
