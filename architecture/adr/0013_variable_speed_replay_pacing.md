---
title: "ADR 0013: Variable Playback Speed for JSONL Replay"
tags: ["adr", "ed-harness", "replay", "pacing", "ingress"]
created_at: "2026-12-29"
last_updated_at: "2026-12-29"
status: "accepted"
---

# ADR 0013: Variable Playback Speed for JSONL Replay

* **Status:** Accepted
* **Date:** 2026-12-29
* **Deciders:** `@mnaatjes`
* **References:**
  * `architecture/adr/0003_ingress_adapters_and_canonical_jsonl_schema.md`
  * `architecture/adr/0008_bootstrap_facade_minimal_cli_and_diataxis_docs.md`
  * `architecture/adr/0012_envelope_analyzer_port_and_facade_improvements.md`

---

## 1. Context and Problem Statement

`JsonlReplayIngressAdapter.stream()` currently yields `HarnessEnvelope` records from `.jsonl` / `.jsonl.gz` as fast as Python can parse them. While max-throughput replay is ideal for `pytest` and CI, replaying a multi-hour capture in ~2 seconds collapses all OTLP/Prometheus metrics into a single scrape sample in Grafana and prevents operators from observing streaming analyzers (`EnvelopeAnalyzerPort`) at a realistic cadence.

Because every `HarnessEnvelope` records nanosecond-resolution `timestamp_ns`, `ed-harness` can support optional variable-speed pacing without breaking offline determinism or `INV-HAR-CORE-01`.

---

## 2. Decision

Add optional pacing parameters to `JsonlReplayIngressAdapter`, `open_replay(...)`, and `ed-harness replay`:

1. **Three Playback Modes (`speed: float | None = None`):**
   * **`speed=None` (default — max throughput):** Preserves current behavior (zero `asyncio.sleep` calls; replays as fast as possible for tests and batch analysis).
   * **`speed=1.0` (real-time):** Replays using actual inter-envelope `timestamp_ns` deltas (`(env.timestamp_ns - prev_ts_ns) / 1_000_000_000`).
   * **`speed > 0` (custom multiplier, e.g. `10.0` or `0.5`):** Scales inter-envelope delay by `1 / speed`. Non-positive values (`<= 0`) raise `ValueError`.
2. **Optional Idle-Gap Clamp (`max_gap_s: float | None = None`):**
   * When `speed is not None` and `max_gap_s is not None`, clamps any single sleep interval to `max_gap_s` seconds (e.g. `5.0`) so long AFK gaps in a capture do not stall replay. Negative values raise `ValueError`.
3. **Out-of-Order Guard:** Multi-ingress captures can have minor millisecond inversions between concurrent streams; negative deltas clamp to `0.0` (`max(0.0, ...)`).

---

## 3. Consequences

* **Positive:** Preserves fast-as-possible default for CI/tests (`INV-TST-OFFLINE-01`) while enabling real-time (`1.0`) and scaled (`Nx`) replay for Grafana time-series and analyzer observation.
* **Negative:** Paced replay runs take proportionally longer wall-clock time when `speed` is set.
