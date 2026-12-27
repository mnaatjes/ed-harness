---
title: "ADR 0004: Driven Sink Adapters, Category Routing, and Tooling Specification"
tags: ["adr", "ed-harness", "sinks", "sqlite", "parquet", "otlp", "composite", "tooling"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0004: Driven Sink Adapters, Category Routing, and Tooling Specification

* **Status:** Accepted
* **Date:** 2026-12-27
* **Deciders:** `@mnaatjes`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0003_ingress_adapters_and_canonical_jsonl_schema.md`
  * `architecture/rfcs/0001_harness_ports_and_sink_adapters_architecture.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

## 1. Context and Problem Statement

`JsonlSinkAdapter` is implemented and verified (ADR 0003 / PR #2). To complete the Stage 1 `DataSinkPort[T]` adapter suite in `src/ed_harness/adapters/driven/`, `ed-harness` requires concrete implementations for `CompositeSinkAdapter`, `SqliteSinkAdapter`, `OtlpSinkAdapter`, and `ParquetSinkAdapter`, along with explicit tooling/dependency boundaries preserving `INV-HAR-WHEEL-01` (minimal core wheel).

**Out of Scope:** Stage 2 `CorpusBundleExporter` (`BundleExportPort`) will be specified and implemented in a separate ADR/PR.

## 2. Decision

### 2.1 Driven Sink Adapters & Required Tooling

| Adapter | File | Tooling / Dependencies | Wheel Scope | Core Behavior & Invariants |
| :--- | :--- | :--- | :--- | :--- |
| **`JsonlSinkAdapter`** *(done)* | `jsonl_sink.py` | Python stdlib (`json`, `gzip`, `pathlib`, `dataclasses`) | Base wheel | Append-only canonical `HarnessEnvelope` `.jsonl` / `.jsonl.gz` (`INV-SNK-APPEND-01`). |
| **`CompositeSinkAdapter`** | `composite_sink.py` | Python stdlib (`collections.abc`, `logging`) | Base wheel | Category-aware fan-out router (`ObservabilityEnvelope` vs. `DomainEnvelope`); fault-isolated `write`/`flush`/`close` (`INV-PORT-FAILSAFE-01`). |
| **`SqliteSinkAdapter`** | `sqlite_sink.py` | Python stdlib (`sqlite3`, `json`, `pathlib`) | Base wheel | Local `.db` WAL-mode staging (`INSERT INTO harness_envelopes ...`) for `raw_telemetry`, `hydrated_model`, `rule_outcome`; rejects `observability_metric` (`INV-SNK-SQLITE-01`, `INV-SNK-APPEND-01`). |
| **`OtlpSinkAdapter`** | `otlp_sink.py` | Optional `[otel]` extra (`opentelemetry-api`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp`) + injected emitter protocol for offline tests | `[otel]` extra | Streams `MetricRecordDTO` (`observability_metric`) only; rejects `DomainEnvelope` (`INV-PORT-OTLP-SCOPE-01`); raises clear `ImportError` if `[otel]` missing and no emitter injected. |
| **`ParquetSinkAdapter`** | `parquet_sink.py` | Optional `[parquet]` extra (`pyarrow`) | `[parquet]` extra | Buffers records in memory and flushes typed columnar `.parquet` part files partitioned by `(category, topic)` without overwriting prior files (`INV-SNK-APPEND-01`); raises clear `ImportError` if `pyarrow` missing. |

### 2.2 Category Routing in `CompositeSinkAdapter`

`CompositeSinkAdapter` accepts explicit sink lists or route bindings:

* `observability_metric` → observability sinks (e.g. `OtlpSinkAdapter`, `JsonlSinkAdapter`)
* `raw_telemetry | hydrated_model | rule_outcome` → domain sinks (e.g. `JsonlSinkAdapter`, `SqliteSinkAdapter`, `ParquetSinkAdapter`)

Per `INV-PORT-FAILSAFE-01`, exceptions raised by any single downstream sink during `write()`, `flush()`, or `close()` are caught and recorded/logged without aborting remaining sinks in the fan-out list.

### 2.3 SQLite Schema (`SqliteSinkAdapter`)

`SqliteSinkAdapter` manages a single normalized table matching `HarnessEnvelope`:

```sql
CREATE TABLE IF NOT EXISTS harness_envelopes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    topic TEXT NOT NULL,
    timestamp_ns INTEGER NOT NULL,
    source TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
```

Writes use parameterized `INSERT INTO` statements (`INV-SNK-APPEND-01`) inside a managed connection, flushed on `flush()` and closed idempotently on `close()`.

## 3. Consequences

* **Positive:** Base `ed-harness` wheel remains zero-external-dependency (`INV-HAR-WHEEL-01`); optional `[otel]` and `[parquet]` tooling is cleanly isolated behind lazy imports and injectable protocols so all unit tests run offline in CI.
* **Negative:** `ParquetSinkAdapter` and `OtlpSinkAdapter` require `uv sync --extra parquet` or `uv sync --extra otel` in environments using those concrete backends directly.
