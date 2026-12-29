---
title: "RFC 0006: ed-harness Sink Invariants and Enforcement Gaps"
tags: ["rfc", "invariants", "sinks", "ed-harness", "governance"]
created_at: "2026-12-29"
last_updated_at: "2026-12-29"
---

# RFC 0006: `ed-harness` Sink Invariants and Enforcement Gaps

* **Status:** Accepted (Promoted to `architecture/adr/0011_sink_invariants_and_enforcement.md`)
* **Date:** 2026-12-29
* **Author:** `@mnaatjes`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/rfcs/0001_harness_ports_and_sink_adapters_architecture.md`
  * `architecture/rfcs/0002_ed_harness_standalone_package_architecture.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

---

## 1. Context and Problem Statement

`ed-harness` is a standalone, domain-blind capture, replay, and sink-routing library consumed by host environments such as `ed-integration-smoke`. As downstream tools (stream analyzers, tailers, and Stage 2 bundle exporters) plug into `ed-harness` sinks and readers, we must keep `ed-harness`'s own boundary and sink invariants explicit and verify that every invariant is enforced at runtime and in CI—not only by convention.

---

## 2. Core `ed-harness` Package Boundary

| Component | Purpose | Allowed Dependencies | Forbidden Dependencies / Actions |
| :--- | :--- | :--- | :--- |
| **`src/ed_harness/`** | Dependency-free capture, normalization (`HarnessEnvelope`), replay, sink routing, and domain-blind driven ports (`BundleCalculatorPort`, `DataSinkPort`, `BundleExportPort`). | Standard library + optional OTel exporter extras (`INV-HAR-WHEEL-01`). | Importing `ed-models`, `ed-state-client`, `ed-rules`, `ed-probes`, or experimental prototypes (`INV-HAR-CORE-01`, `INV-HAR-PROTO-01`). |

---

## 3. Sink Invariants (Data Type vs. Output Target)

`ed-harness` sinks are partitioned by **both** persistence format and **semantic `DataCategory`** (`raw_telemetry`, `hydrated_model`, `rule_outcome`, `observability_metric`):

| Sink Adapter | Accepted Categories | Rejected Categories | Governing Invariant |
| :--- | :--- | :--- | :--- |
| **`OtlpSinkAdapter`** | `observability_metric` (`MetricRecord` only) | `raw_telemetry`, `hydrated_model`, `rule_outcome`, unstructured text/JSON reports | `INV-PORT-OTLP-SCOPE-01` |
| **`SqliteSinkAdapter`** | `raw_telemetry`, `hydrated_model`, `rule_outcome` | `observability_metric` (prevents multi-million-row latency bloat) | `INV-SNK-SQLITE-01` |
| **`JsonlSinkAdapter` / `ParquetSinkAdapter`** | All 4 `DataCategory` values (append-only) | Overwrites, truncation, or destructive mutation | `INV-SNK-APPEND-01` |
| **`CompositeSinkAdapter`** | Routes `observability_metric` to observability sinks; routes domain envelopes to domain sinks | Allowing one failing sink to drop writes to other sinks | `INV-PORT-FAILSAFE-01` |
| **`BundleExportPort` (`Stage 2`)** | Offline read-only `.jsonl`, `.parquet`, or `.db` captures + `BundleCalculatorPort` JSON artifacts | Running inside live `IngressPort -> DataSinkPort` path; mutating captures; leaking hostnames/keys | `INV-EGR-STAGE2-01`, `INV-EGR-RO-01`, `INV-EGR-REDACT-01` |

---

## 4. `ed-harness` Enforcement Gaps

The following invariants are codified in RFC 0003 and require explicit verification and automated checks inside `ed-harness`:

1. **Runtime Guard Parity on `OtlpSinkAdapter` and `SqliteSinkAdapter`:** Confirm both adapters enforce `INV-PORT-OTLP-SCOPE-01` and `INV-SNK-SQLITE-01` at runtime (raising `TypeError` or `ValueError` on disallowed `DataCategory`), not solely via static `mypy` generics.
2. **Read-Only Replay & Reader Guarantee:** Confirm `JsonlReplayIngressAdapter` and any future reader helpers (`iter_envelopes`) open capture files strictly read-only (`INV-EGR-RO-01`).
3. **Wheel Dependency Audit:** CI in `ed-harness` must verify `pyproject.toml` `[project].dependencies` contains zero `ed-*` fleet packages (`INV-HAR-CORE-01`, `INV-HAR-WHEEL-01`).

---

## 5. Proposed Enforcement Checklist

1. Add runtime `DataCategory` rejection tests for `OtlpSinkAdapter` and `SqliteSinkAdapter` in `tests/` if not already covered.
2. Add a CI/test check asserting `ed-harness` package metadata has zero `ed-*` runtime dependencies.
3. Enforce read-only file opening across all replay and Stage 2 bundle reader paths.
