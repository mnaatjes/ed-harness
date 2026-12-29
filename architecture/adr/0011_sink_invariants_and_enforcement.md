---
title: "ADR 0011: ed-harness Sink Invariants and Enforcement"
tags: ["adr", "invariants", "sinks", "ed-harness", "governance"]
created_at: "2026-12-29"
last_updated_at: "2026-12-29"
status: "accepted"
---

# ADR 0011: `ed-harness` Sink Invariants and Enforcement

* **Status:** Accepted
* **Date:** 2026-12-29
* **Deciders:** `@mnaatjes`
* **Promoted From:** `architecture/rfcs/0006_sink_invariants_and_enforcement_gaps.md`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0004_driven_sink_adapters_and_tooling.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

---

## 1. Context and Problem Statement

`ed-harness` serves as a standalone, domain-blind capture, replay, and sink-routing library for host environments such as `ed-integration-smoke`. As downstream tools plug into `ed-harness` sinks and readers, `ed-harness` must codify and automatically test its sink data-category guards, read-only replay guarantees, and zero-fleet dependency boundary.

---

## 2. Decision

We adopt the sink invariants and enforcement rules from RFC 0006 as binding constraints on `ed-harness`:

### 2.1 Sink Partitioning by Format and `DataCategory`

| Sink Adapter | Accepted Categories | Rejected Categories | Governing Invariant |
| :--- | :--- | :--- | :--- |
| **`OtlpSinkAdapter`** | `observability_metric` (`MetricRecord` only) | `raw_telemetry`, `hydrated_model`, `rule_outcome`, unstructured text/JSON reports | `INV-PORT-OTLP-SCOPE-01` |
| **`SqliteSinkAdapter`** | `raw_telemetry`, `hydrated_model`, `rule_outcome` | `observability_metric` (prevents multi-million-row latency bloat) | `INV-SNK-SQLITE-01` |
| **`JsonlSinkAdapter` / `ParquetSinkAdapter`** | All 4 `DataCategory` values (append-only) | Overwrites, truncation, or destructive mutation | `INV-SNK-APPEND-01` |
| **`CompositeSinkAdapter`** | Routes `observability_metric` to observability sinks; routes domain envelopes to domain sinks | Allowing one failing sink to drop writes to other sinks | `INV-PORT-FAILSAFE-01` |
| **`BundleExportPort` (`Stage 2`)** | Offline read-only `.jsonl`, `.parquet`, or `.db` captures + `BundleCalculatorPort` JSON artifacts | Running inside live `IngressPort -> DataSinkPort` path; mutating captures; leaking hostnames/keys | `INV-EGR-STAGE2-01`, `INV-EGR-RO-01`, `INV-EGR-REDACT-01` |

### 2.2 Verified Runtime Guards & Required Test Enforcement

1. **Runtime Guard Parity:** `OtlpSinkAdapter` (`src/ed_harness/adapters/driven/otlp_sink.py`) and `SqliteSinkAdapter` (`src/ed_harness/adapters/driven/sqlite_sink.py`) enforce `INV-PORT-OTLP-SCOPE-01` and `INV-SNK-SQLITE-01` at runtime; contract tests in `tests/unit/test_sink_adapters.py` must cover every disallowed `DataCategory`.
2. **Read-Only Replay Guarantee:** `JsonlReplayIngressAdapter` (`src/ed_harness/adapters/driving/jsonl_replay_ingress.py`) and all future reader helpers must open capture files read-only (`INV-EGR-RO-01`) and be verified by unit tests in `tests/unit/test_ingress_adapters.py`.
3. **Wheel Dependency Audit:** `tests/architecture/test_harness_invariants.py` must parse `pyproject.toml` `[project].dependencies` and fail if any `ed-*` fleet package is introduced (`INV-HAR-CORE-01`, `INV-HAR-WHEEL-01`).

---

## 3. Consequences

* **Positive:** Sink invariants are enforced both at runtime and in automated tests, protecting host environments against accidental metric/domain mixing or fleet dependency leakage.
* **Negative:** Adding any new sink adapter or replay reader requires corresponding negative `DataCategory` or read-only tests.
