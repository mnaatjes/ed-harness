---
title: "RFC 0007: EnvelopeAnalyzerPort, AnalyzerSinkAdapter, and Facade Improvements"
tags: ["rfc", "ed-harness", "ports", "analyzers", "facade"]
created_at: "2026-12-29"
last_updated_at: "2026-12-29"
---

# RFC 0007: `EnvelopeAnalyzerPort`, `AnalyzerSinkAdapter`, and Facade Improvements

* **Status:** Draft
* **Date:** 2026-12-29
* **Author:** `@mnaatjes`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0005_corpus_bundle_exporter_and_calculator_protocol.md`
  * `architecture/adr/0011_sink_invariants_and_enforcement.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

---

## 1. Context and Problem Statement

`ed-harness` already supports pluggable Stage 2 offline calculations via `BundleCalculatorPort` (`export_corpus_bundle(..., calculators=[...])`). However, host environments such as `ed-integration-smoke` also need to run stateful, domain-specific stream analyzers (e.g., timing skew or value divergence) across **both** live and replay `HarnessEnvelope` streams without:

1. Duplicating JSONL/stream wiring or sink fan-out plumbing in every host script.
2. Putting *Elite Dangerous* domain logic inside `ed-harness` (`INV-HAR-CORE-01`, `INV-HAR-PROTO-01`).
3. Reaching into deep internal `ed_harness.adapters.*` modules for common sink, replay, and multi-ingress operations.

---

## 2. Decision & Port Design (Domain-Blind)

Mirroring `BundleCalculatorPort`, `ed-harness` defines the **domain-blind** streaming port and sink bridge while host repositories supply the domain analyzer implementations.

**Single Streaming Port (`INV-ING-PARITY-01`):** Define **one** `EnvelopeAnalyzerPort` rather than separate `LiveAnalyzerPort` and `ReplayAnalyzerPort` interfaces. Because both `live` and `replay` stream identical `HarnessEnvelope` objects through `CompositeSinkAdapter`, one port guarantees write-once, run-everywhere parity. Stage 2 offline bundles continue to use `BundleCalculatorPort`.

### 2.1 `EnvelopeAnalyzerPort` (`ed_harness.core.ports.driven.analyzer_port`)

```python
from collections.abc import Sequence
from typing import Any, Protocol

from ed_harness.core.domain.envelope import DataCategory, HarnessEnvelope
from ed_harness.core.ports.base import DrivenPort


class EnvelopeAnalyzerPort(DrivenPort, Protocol):
    """Domain-blind streaming analyzer port over HarnessEnvelope streams."""

    @property
    def name(self) -> str:
        """Unique identifier for registry lookup and report naming."""
        ...

    @property
    def categories(self) -> frozenset[DataCategory]:
        """Envelope categories this analyzer inspects."""
        ...

    def process(self, envelope: HarnessEnvelope[Any]) -> Sequence[Any]:
        """Consume one envelope and return 0+ MetricRecord objects."""
        ...

    def flush(self) -> Sequence[Any]:
        """Emit any pending window-expiry or timeout MetricRecord objects."""
        ...

    def summary(self) -> dict[str, Any]:
        """Return structured end-of-run summary data."""
        ...
```

### 2.2 `AnalyzerSinkAdapter` (`ed_harness.adapters.driven.analyzer_sink`)

`AnalyzerSinkAdapter` implements `DataSinkPort[Any]` and bridges one or more `EnvelopeAnalyzerPort` instances into `CompositeSinkAdapter`:

1. **`write(envelope)`:** Skips envelopes whose `category` is not in `analyzer.categories`; otherwise calls `analyzer.process(envelope)` and forwards any returned `MetricRecord`s (wrapped as `HarnessEnvelope(category="observability_metric", ...)`) to the configured observability sink (`OtlpSinkAdapter`).
2. **`flush()`:** Calls `analyzer.flush()` and forwards pending `MetricRecord`s.
3. **`close()`:** Flushes pending metrics and passes each analyzer's `(name, summary())` to an optional `report_dir` writer or callback supplied by the host environment.

---

## 3. Facade Improvements (`ed_harness.__init__`)

Without adding any fleet dependencies (`INV-HAR-CORE-01`), expose the following helpers at `ed_harness`:

1. **`HarnessEnvelope.now(category, topic, source, payload)`:** Auto-populates `timestamp_ns=time.time_ns()`.
2. **`iter_envelopes(path, *, categories=None, sources=None)`:** Read-only (`INV-EGR-RO-01`) `.jsonl`/`.jsonl.gz` iterator returning `HarnessEnvelope[Any]` without `JsonlReplayIngressAdapter` boilerplate.
3. **Top-Level Sink & Replay Factories:** Export `create_composite_sink(...)` and `open_replay(...)` alongside `EnvelopeAnalyzerPort` and `AnalyzerSinkAdapter`.
4. **`create_multi_capture_pipeline(ingresses, sink)`:** Domain-agnostic concurrent multi-ingress supervisor helper in `ed_harness.bootstrap.supervisor` complementing single-ingress `create_capture_pipeline()`.
