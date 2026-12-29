---
title: "ADR 0012: EnvelopeAnalyzerPort, AnalyzerSinkAdapter, and Facade Improvements"
tags: ["adr", "ed-harness", "ports", "analyzers", "facade", "diataxis"]
created_at: "2026-12-29"
last_updated_at: "2026-12-29"
status: "accepted"
---

# ADR 0012: `EnvelopeAnalyzerPort`, `AnalyzerSinkAdapter`, and Facade Improvements

* **Status:** Accepted
* **Date:** 2026-12-29
* **Deciders:** `@mnaatjes`
* **Promoted From:** `architecture/rfcs/0007_envelope_analyzer_port_and_facade_improvements.md`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0005_corpus_bundle_exporter_and_calculator_protocol.md`
  * `architecture/adr/0008_bootstrap_facade_minimal_cli_and_diataxis_docs.md`
  * `architecture/adr/0011_sink_invariants_and_enforcement.md`

---

## 1. Context and Problem Statement

`ed-harness` provides `BundleCalculatorPort` for Stage 2 offline corpus exports, but host environments such as `ed-integration-smoke` also require a domain-blind streaming analyzer contract that operates across **both** `live` and `replay` regimes without duplicating JSONL/sink plumbing, importing *Elite Dangerous* fleet packages (`INV-HAR-CORE-01`), or reaching into internal `ed_harness.adapters.*` modules.

---

## 2. Decision

### 2.1 Streaming Analyzer Port & Sink Bridge (Domain-Blind)

1. **Single Streaming Port (`INV-ING-PARITY-01`):** Define one `EnvelopeAnalyzerPort` (`ed_harness.core.ports.driven.analyzer_port`) rather than separate live/replay ports, alongside `AnalyzerOutput(metrics, findings)`. Stage 2 offline exports continue to use `BundleCalculatorPort`.
2. **Real-Time Dual Outputs (`ROUTE_B`):**
   * `process(envelope)` returns `AnalyzerOutput(metrics, findings)` so analyzers emit both quantitative `MetricRecordDTO`s (forwarded immediately to `OtlpSinkAdapter` without self-loops) and real-time descriptive findings (appended immediately to `<report_dir>/<regime>_<ts>_<analyzer>_findings.jsonl`).
   * `flush()` drains pending window-expiry metrics/findings and updates `<report_dir>/<regime>_<ts>_<analyzer>.json` (`summary()` snapshot) mid-run without closing the analyzer.
   * `close()` performs a final `flush()`, writes the final `summary()` snapshot, and closes handles.
3. **Internal Buffering & `ROUTE_A` Isolation (`INV-PORT-FAILSAFE-01`):** Stateful analyzers maintain their own internal bounded buffer (`deque` / time-windowed dict). `CompositeSinkAdapter.write()` fans out synchronously on a single event loop so `ROUTE_B` never mutates, skips, or races with `ROUTE_A` (`JsonlSinkAdapter`, `SqliteSinkAdapter`).

```mermaid
flowchart LR
    ING["IngressPort<br/>(Live or Replay)"] --> ENV["HarnessEnvelope&lt;T&gt;<br/>(Frozen Carrier)"]
    ENV --> COMP["CompositeSinkAdapter<br/>(Sequential Atomic Fan-Out)"]

    subgraph ROUTE_A["ROUTE_A: Primary Capture Sinks"]
        JSONL["JsonlSinkAdapter<br/>(Domain + OTel)"]
        SQLITE["SqliteSinkAdapter<br/>(Domain Only)"]
    end

    subgraph ROUTE_B["ROUTE_B: Analyzer Bridge &amp; Real-Time Outputs"]
        ASINK["AnalyzerSinkAdapter<br/>(Filters by DataCategory)"]
        PORT["EnvelopeAnalyzerPort<br/>(Internal Bounded Buffer)"]
        OTLP["OtlpSinkAdapter<br/>(MetricRecordDTO Only)"]
        FIND["*_findings.jsonl<br/>(Real-Time Descriptive Stream)"]
        SNAP["*.json Snapshot<br/>(flush() Checkpoints + close())"]
    end

    COMP --> JSONL
    COMP --> SQLITE
    COMP --> ASINK
    ASINK --> PORT
    PORT -->|"0+ MetricRecordDTO (live)"| OTLP
    PORT -->|"0+ findings (live)"| FIND
    PORT -->|"summary() on flush()/close()"| SNAP
```

### 2.2 Facade Improvements (`ed_harness.__init__`)

Without adding any fleet dependencies (`INV-HAR-CORE-01`), expose:

1. `HarnessEnvelope.now(category, topic, source, payload)` (auto-populating `timestamp_ns=time.time_ns()`).
2. `iter_envelopes(path, *, categories=None, sources=None)` (read-only `.jsonl`/`.jsonl.gz` iterator, `INV-EGR-RO-01`).
3. Top-level exports for `EnvelopeAnalyzerPort`, `AnalyzerOutput`, `AnalyzerSinkAdapter`, `create_composite_sink(...)`, and `open_replay(...)`.
4. `create_multi_capture_pipeline(ingresses, sink)` in `ed_harness.bootstrap.supervisor`.

---

## 3. Required Diátaxis Documentation Updates (Post-Implementation)

Once the implementation of this ADR is complete, update the user-facing `docs/` plane as follows:

| Quadrant | File | Action | Required Content |
| :--- | :--- | :--- | :--- |
| **How-To** | `docs/how-to/write_custom_envelope_analyzer.md` | **Create** | Step-by-step guide (mirroring `write_custom_bundle_calculator.md`) showing how to implement `EnvelopeAnalyzerPort`, return `AnalyzerOutput(metrics, findings)`, manage an internal bounded buffer, wire `AnalyzerSinkAdapter` with `report_dir` & `regime`, and use `flush()` checkpoints. |
| **Reference** | `docs/reference/cli_and_facade_api.md` | **Update** | Document the new public exports (`EnvelopeAnalyzerPort`, `AnalyzerOutput`, `AnalyzerSinkAdapter`, `HarnessEnvelope.now`, `iter_envelopes`, `create_composite_sink`, `open_replay`, `create_multi_capture_pipeline`). |
| **Explanation** | `docs/explanation/two_stage_pipeline_and_boundaries.md` | **Update** | Explain `ROUTE_A` vs. `ROUTE_B` parallel-tap streaming analysis (`AnalyzerSinkAdapter`) vs. Stage 2 offline `BundleCalculatorPort` batch exports. |

---

## 4. Consequences

* **Positive:** Host environments (`ed-integration-smoke`) gain real-time quantitative and descriptive stream analysis with live/replay parity, zero fleet coupling in `ed-harness`, and clean top-level facade imports.
* **Negative:** `AnalyzerSinkAdapter` must manage open `*_findings.jsonl` file handles safely across `flush()` and idempotent `close()` calls.
