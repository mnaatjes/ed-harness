---
title: "ADR 0009: Continuous Stdlib SSE Streaming for ed-harness capture"
tags: ["adr", "ed-harness", "cli", "sse", "capture"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0009: Continuous Stdlib SSE Streaming for `ed-harness capture`

* **Status:** Accepted
* **Date:** 2026-12-27
* **Deciders:** `@mnaatjes`
* **Related:**
  * `architecture/adr/0008_bootstrap_facade_minimal_cli_and_diataxis_docs.md`
  * `architecture/adr/0007_live_smoke_suite_architecture_and_invariants.md`

---

## 1. Context and Problem Statement

In `ed-harness v0.3.0`, `ed-harness capture` wired `EdTelemetryHttpIngressAdapter` to `fetch_bounded_events()`, which performs a single HTTP `GET /api/v1/events/query` request and exits immediately after receiving the server's default 100 buffered events (`processed=100`). As a result, live capture sessions (such as `ed-integration-smoke`'s `scripts/session.py live`) terminated immediately instead of streaming live gameplay events continuously.

---

## 2. Decision

Wire `ed-harness capture` to a continuous Server-Sent Events (SSE) async generator (`stream_telemetry_sse()` in `ed_harness.adapters.driving.ed_telemetry_ingress`) reading `GET /api/v1/stream`:

* **Zero external dependencies:** Implement `stream_telemetry_sse()` using Python standard-library `urllib.request` + `asyncio.to_thread`, preserving `dependencies = []` in `pyproject.toml`.
* **Bounded smoke tests unchanged:** Keep `fetch_bounded_events()` in `ed_harness.testing.smoke` exclusively for bounded `pytest -m smoke` verification.
* **Shutdown behavior:** `ed-harness capture` remains open streaming live SSE `data:` JSON frames until `SIGINT`/`SIGTERM` or `--max-events` is reached.
