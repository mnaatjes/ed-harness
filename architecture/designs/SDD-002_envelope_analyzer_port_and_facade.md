---
title: "SDD-002: EnvelopeAnalyzerPort, AnalyzerSinkAdapter, and Facade Improvements"
tags: ["sdd", "design", "ed-harness", "ports", "analyzers", "facade"]
created_at: "2026-12-29"
last_updated_at: "2026-12-29"
status: "accepted"
---

# SDD-002: `EnvelopeAnalyzerPort`, `AnalyzerSinkAdapter`, and Facade Improvements

* **Status:** Accepted
* **Date:** 2026-12-29
* **Author:** `@mnaatjes`
* **Governing ADR:** `architecture/adr/0012_envelope_analyzer_port_and_facade_improvements.md`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0011_sink_invariants_and_enforcement.md`
  * `architecture/designs/SDD-001_ed_harness_scaffold_and_invariant_enforcement.md`

---

## 1. Purpose & Scope

This Software Design Document specifies the exact module layout, class/function signatures, runtime behaviors, error-isolation semantics, and test plan for implementing ADR 0012 inside `ed-harness` (`src/ed_harness/`), while preserving `INV-HAR-CORE-01` (zero `ed-*` fleet dependencies) and `INV-HAR-PKG-01` (flat adapter modules).

---

## 2. Module & File Architecture

| Module Path | Layer | Responsibility |
| :--- | :--- | :--- |
| `src/ed_harness/core/domain/envelope.py` | Core Domain | Add `HarnessEnvelope.now(...)` convenience constructor |
| `src/ed_harness/core/ports/driven/analyzer_port.py` | Core Driven Port | Define `AnalyzerOutput` dataclass and `EnvelopeAnalyzerPort` protocol |
| `src/ed_harness/adapters/driven/analyzer_sink.py` | Driven Adapter | Implement `AnalyzerSinkAdapter(DataSinkPort[Any])` |
| `src/ed_harness/adapters/driving/jsonl_replay_ingress.py` | Driving / Reader | Add read-only `iter_envelopes(...)` helper |
| `src/ed_harness/bootstrap/supervisor.py` | Bootstrap Facade | Add `create_composite_sink(...)`, `open_replay(...)`, `create_multi_capture_pipeline(...)` |
| `src/ed_harness/__init__.py` | Public Facade | Export all new ports, dataclasses, adapters, and factory helpers |

---

## 3. Detailed Component Specifications

### 3.1 `HarnessEnvelope.now` (`core/domain/envelope.py`)

```python
@classmethod
def now(
    cls,
    category: DataCategory,
    topic: str,
    source: str,
    payload: T,
) -> HarnessEnvelope[T]:
    """Construct a HarnessEnvelope stamped with time.time_ns()."""
    return cls(
        category=category,
        topic=topic,
        timestamp_ns=time.time_ns(),
        source=source,
        payload=payload,
    )
```

### 3.2 `AnalyzerOutput` & `EnvelopeAnalyzerPort` (`core/ports/driven/analyzer_port.py`)

* `AnalyzerOutput` is a frozen dataclass with `metrics: Sequence[Any] = ()` and `findings: Sequence[dict[str, Any]] = ()`.
* `EnvelopeAnalyzerPort(DrivenPort, Protocol)` defines:
  * `name: str` (property)
  * `categories: frozenset[DataCategory]` (property)
  * `process(self, envelope: HarnessEnvelope[Any]) -> AnalyzerOutput`
  * `flush(self) -> AnalyzerOutput`
  * `summary(self) -> dict[str, Any]`

### 3.3 `AnalyzerSinkAdapter` (`adapters/driven/analyzer_sink.py`)

Constructor:

```python
class AnalyzerSinkAdapter:
    def __init__(
        self,
        analyzers: Sequence[EnvelopeAnalyzerPort],
        *,
        observability_sink: DataSinkPort[Any] | None = None,
        report_dir: Path | None = None,
        regime: str = "live",
        session_id: str | None = None,
        flush_interval_events: int = 100,
    ) -> None: ...
```

Runtime behavior:

1. **Startup / Naming:** Resolves `session_id` (default UTC `YYYYMMDD_HHMMSS`). For each analyzer `<name>`:
   * Findings path: `<report_dir>/<regime>_<session_id>_<name>_findings.jsonl`
   * Snapshot path: `<report_dir>/<regime>_<session_id>_<name>.json`
2. **`write(envelope)`:**
   * For each analyzer where `envelope.category in analyzer.categories`:
     * Calls `output = analyzer.process(envelope)`.
     * For each metric in `output.metrics`: wraps in `HarnessEnvelope(category="observability_metric", topic=f"analyzer.{analyzer.name}", timestamp_ns=envelope.timestamp_ns, source=f"analyzer.{analyzer.name}", payload=metric)` and writes to `observability_sink` if present. Never re-enters `analyzer.process()` (prevents self-loops).
     * For each finding dict in `output.findings`: appends JSON line to `<name>_findings.jsonl` (if `report_dir` is set).
   * Increments event counter; if `flush_interval_events > 0` and counter reaches threshold, invokes `self.flush()`.
3. **`flush()`:**
   * Calls `analyzer.flush()`, emits pending `metrics` and `findings`, flushes open `_findings.jsonl` handles, and atomically writes `analyzer.summary()` to `<name>.json` (write to `.tmp` then `os.replace`).
4. **`close()`:**
   * Idempotent: calls `flush()` once, closes all open `_findings.jsonl` file handles, and marks closed.

### 3.4 `iter_envelopes` & Facade Factories

* **`iter_envelopes(path: Path, *, categories: frozenset[DataCategory] | None = None, sources: frozenset[str] | None = None) -> Iterator[HarnessEnvelope[Any]]`:** Opens `.jsonl` or `.jsonl.gz` read-only (`"rt"`, `INV-EGR-RO-01`), parses and validates each `HarnessEnvelope`, and yields matching entries.
* **`open_replay(path: Path) -> JsonlReplayIngressAdapter`:** Returns a configured `JsonlReplayIngressAdapter(path)`.
* **`create_composite_sink(*, domain_sinks=(), observability_sinks=(), shared_sinks=()) -> CompositeSinkAdapter`:** Ergonomic factory on `ed_harness`.
* **`create_multi_capture_pipeline(ingresses: Sequence[IngressPort[Any]], sink: DataSinkPort[Any], *, max_events_per_ingress: int | None = None) -> MultiHarnessSupervisor`:** Runs `ingresses` concurrently on one `asyncio` event loop with per-ingress fault isolation, calling `sink.flush()` and `sink.close()` in `finally`.

---

## 4. Verification & Test Matrix

| Test File | Test Cases |
| :--- | :--- |
| `tests/unit/test_ports_and_envelopes.py` | `HarnessEnvelope.now()` stamps non-negative `timestamp_ns`; `AnalyzerOutput` defaults |
| `tests/unit/test_analyzer_sink.py` | Category filtering, `OtlpSinkAdapter` metric forwarding, self-loop prevention on `observability_metric`, live `*_findings.jsonl` appends, periodic `flush()` `.json` snapshots, idempotent `close()`, `CompositeSinkAdapter` `ROUTE_A`/`ROUTE_B` isolation |
| `tests/unit/test_ingress_adapters.py` | `iter_envelopes()` category/source filtering, `.jsonl.gz` support, read-only guarantee |
| `tests/unit/test_bootstrap_facade_and_cli.py` | `open_replay()`, `create_composite_sink()`, `create_multi_capture_pipeline()` concurrent fault isolation |
| `tests/architecture/test_harness_invariants.py` | `INV-HAR-CORE-01` & `INV-HAR-WHEEL-01` remain green |
