---
title: "ADR 0010: OTLP Capture Pipeline Metrics in OtlpSinkAdapter"
tags: ["adr", "ed-harness", "otel", "otlp", "metrics", "observability"]
created_at: "2026-12-28"
last_updated_at: "2026-12-28"
status: "accepted"
---

# ADR 0010: OTLP Capture Pipeline Metrics in `OtlpSinkAdapter`

* **Status:** Accepted
* **Date:** 2026-12-28
* **Deciders:** `@mnaatjes`
* **Related:**
  * `architecture/adr/0004_driven_sink_adapters_and_tooling.md`
  * `architecture/adr/0009_live_sse_capture_streaming.md`

---

## 1. Context and Problem Statement

`OtlpSinkAdapter` (`INV-PORT-OTLP-SCOPE-01`) only emits `MetricRecordDTO` gauges when `observability_metric` envelopes are routed to it. During live `ed-harness capture` and `ed-harness replay`, only `raw_telemetry` envelopes flow through `CompositeSinkAdapter`, leaving Prometheus/Grafana dashboards (`ed_harness_capture_envelopes_total`, `ed_harness_capture_errors_total`, `ed_harness_capture_latency_ms_bucket`) with no data.

---

## 2. Decision

Add `record_capture(category, topic, latency_ms, error_type=None)` to `OtlpSinkAdapter` and invoke it from `CompositeSinkAdapter.write()` for non-metric envelopes:

* **Preserves `INV-PORT-OTLP-SCOPE-01`:** `OtlpSinkAdapter.write()` continues to reject non-`observability_metric` envelopes.
* **Emitted OTel instruments:**
  * `ed_harness_capture_envelopes` (`Counter`, attributes: `category`, `topic`)
  * `ed_harness_capture_errors` (`Counter`, attribute: `error_type`)
  * `ed_harness_capture_latency_ms` (`Histogram`, `unit="ms"`, attributes: `category`, `topic`)
* **Fault isolation (`INV-PORT-FAILSAFE-01`):** Errors in `record_capture()` are caught and logged by `CompositeSinkAdapter` without interrupting domain writes.
