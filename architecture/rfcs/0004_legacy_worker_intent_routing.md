---
title: "RFC 0004: Intent-Based Routing for Legacy Worker Decomposition"
tags: ["rfc", "ed-harness", "workers", "decomposition", "replay", "calculators", "otlp"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "draft"
---

# RFC 0004: Intent-Based Routing for Legacy Worker Decomposition

## 1. Context & Scope

When migrating away from `ed-smoke-harness`'s monolithic workers (`raw_corpus_harvester.py`, `reducer_audit_worker.py`, `relationship_audit_worker.py`, `latency_audit_worker.py`, `realtime_latency_worker.py`, `game_state_worker.py`, `exobio_bayesian_worker.py`), each worker often mixes **software correctness checks**, **summary statistics**, **live latency monitoring**, and **exploratory domain math**.

This RFC defines the **intent-based routing rule** for where each responsibility belongs in the `ed-harness` + `ed-integration-smoke` architecture. Actual decomposition of legacy worker code remains deferred to a future, separately agreed stage.

## 2. Intent-Based Routing Matrix

| Intent | Example from Legacy Workers | Target Home | Rationale |
| :--- | :--- | :--- | :--- |
| **Pass/Fail Software Contract Check** | "Does `ed-state-client` reduce this event stream without errors or invariant violations?" (`reducer_audit_worker.py`, `test_worker.py`) | **`tests/replay/`** (or `tests/unit/`) | Deterministic pass/fail regression tests belong in `pytest` over `.jsonl` fixtures. |
| **Repeatable Summary Metrics** | Event co-occurrence counts, `avg_delta_ms` (`relationship_audit_worker.py`) | **`BundleCalculatorPort`** in `ed_harness.core.calculators` | Pure, reusable cross-dataset math computed on every Stage 2 bundle export. |
| **Live Latency Monitoring** | Real-time `ingest_latency_ms` / `apply_event_ms` (`realtime_latency_worker.py`) | **`OtlpSinkAdapter` → Grafana / OTel** | High-frequency scalar timings belong in time-series observability backends, not SQLite or `pytest`. |
| **Ad-Hoc / Exploratory Queries** | "Which star systems matched criteria X between timestamps A and B?" (`latency_audit_worker.py` ad-hoc slices) | **`ed-integration-smoke/scripts/`** (DuckDB / Python) | Exploratory queries over `.jsonl` / `.parquet` outputs must stay out of `tests/` so `pytest` stays fast and deterministic. |
| **Domain Prototypes** | `exobio_bayesian_worker.py` | **`ed-integration-smoke/prototypes/`** | Experimental domain applications consume `IngressPort` (`--live` vs. `--replay`) outside `ed-harness`. |

## 3. Core Rule

* **`tests/replay/` is strictly for pass/fail regression assertions**—never for exploratory or descriptive data analysis.
* **Descriptive, repeatable bundle summaries** go into `BundleCalculatorPort` implementations.
* **Exploratory queries** run offline in `ed-integration-smoke/scripts/` against exported `.jsonl` or `.parquet` datasets.
