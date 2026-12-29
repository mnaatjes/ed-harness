---
title: "ADR 0014: Decouple ed-monitor, ed-probes, and ed-rules; Add Native MetricRecord"
tags: ["adr", "ed-harness", "metrics", "decoupling", "invariants"]
created_at: "2026-12-29"
last_updated_at: "2026-12-29"
status: "proposed"
---

# ADR 0014: Decouple `ed-monitor`, `ed-probes`, and `ed-rules`; Add Native `MetricRecord`

* **Status:** Proposed
* **Date:** 2026-12-29
* **Deciders:** `@mnaatjes`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0012_envelope_analyzer_port_and_facade_improvements.md`

---

## 1. Context and Problem Statement

`ed-harness` already has zero runtime dependencies on `ed-monitor`, `ed-probes`, or `ed-rules`, and routes observability metrics through `MetricRecordDTO`, `AnalyzerOutput.metrics`, and `OtlpSinkAdapter`. However:

1. Downstream analyzer implementations currently depend on `ed-monitor` solely to instantiate its 6-field `MetricRecord` dataclass matching `MetricRecordDTO`.
2. `ed-harness` still carries legacy driving adapters (`monitor_bus_ingress.py`, `ed_rules_ingress.py`), `DecisionDTO`, and rule-outcome calculator references tied to `ed-monitor`, `ed-probes`, and `ed-rules` that are unused across the fleet.

To complete decoupling from `ed-monitor`, `ed-probes`, and `ed-rules` (without requiring immediate deletion of those upstream repositories), `ed-harness` should own the concrete `MetricRecord` value object natively and retire the unused driving adapters.

---

## 2. Decision

1. **Add Native `MetricRecord` in `core/domain/`:**
   * Define a frozen, slotted `MetricRecord` dataclass in `src/ed_harness/core/domain/` (e.g., `metrics.py` or `models.py`) implementing `MetricRecordDTO` (`timestamp_ns: int`, `source: str`, `kind: str`, `name: str`, `value: int | float | bool`, `detail: dict[str, Any] | str | None = None`).
   * Re-export `MetricRecord` from `ed_harness.__init__` so consumers (`EnvelopeAnalyzerPort` implementations) import `MetricRecord` directly from `ed_harness`.
   * Preserve scalar-only validation (`int | float | bool` for `value`; reject `None` or nested dicts as `value`) consistent with `OtlpSinkAdapter`.

2. **Retire Unused `ed-monitor` / `ed-probes` / `ed-rules` Driving Adapters & Contracts:**
   * Remove `src/ed_harness/adapters/driving/monitor_bus_ingress.py` and `src/ed_harness/adapters/driving/ed_rules_ingress.py` (and their exports, if any).
   * Clean up `ed-monitor` / `ed-probes` / `ed-rules` references in `src/ed_harness/core/ports/base.py` (`DecisionDTO`, `MetricRecordDTO` docstrings), `src/ed_harness/core/calculators/extended.py` (if rule-outcome aggregation is retired), and associated unit/replay test fixtures (replacing `"ed-monitor"` / `"ed-probes"` / `"ed-rules"` fixture literals with native `ed-harness` / `MetricRecord` fixtures).

3. **Keep `INV-HAR-CORE-01` Intact:**
   * `MetricRecord` uses stdlib `dataclasses` only, adding zero external dependencies to `ed-harness` core.

---

## 3. Consequences

* **Positive:** `ed-harness` becomes self-contained for analyzer metric emission (`MetricRecord` + `AnalyzerOutput` + `OtlpSinkAdapter`); removes dead driving adapters (`monitor_bus_ingress.py`, `ed_rules_ingress.py`) and simplifies maintenance.
* **Negative:** Any caller still importing `EdRulesIngressAdapter` or `MonitorBusIngressAdapter` from `ed-harness` must be updated or pinned to an earlier `ed-harness` tag before upgrading.
