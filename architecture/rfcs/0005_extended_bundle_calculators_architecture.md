---
title: "RFC 0005: Extended BundleCalculatorPort Suite for Stage 2 Corpus Export"
tags: ["rfc", "ed-harness", "calculators", "export", "edmc", "invariants"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "draft"
---

# RFC 0005: Extended `BundleCalculatorPort` Suite for Stage 2 Corpus Export

## 1. Context & Scope

[ADR 0005](file:///home/michael/src/github.com/mnaatjes/ed-harness/architecture/adr/0005_corpus_bundle_exporter_and_calculator_protocol.md) established `BundleCalculatorPort` and two built-in calculators (`FrequencyCalculator` and `PropertyInventoryCalculator`). Based on analysis of `ed-smoke-harness`'s legacy data stores (`store.py`, `corpus_store.py`) and `EDMarketConnector` (`stats.py`, `monitor.py`, `edmc_data.py`), this RFC specifies six additional pure, zero-I/O `BundleCalculatorPort` implementations for `ed_harness.core.calculators`.

**Scope Constraint:** All six calculators operate strictly in Stage 2 (`CorpusBundleExporter`) over `Iterable[HarnessEnvelope[Any]]`. They never modify Stage 1 sinks or introduce external I/O dependencies (`INV-HAR-CORE-01`).

## 2. Approved Calculators

| Calculator | `artifact_name` | Input Categories / Fields | Output Summary & Downstream Value |
| :--- | :--- | :--- | :--- |
| **`CoOccurrenceCalculator`** | `event_relationships.json` | `HarnessEnvelope.topic`, `timestamp_ns` (configurable `window_ms=2000.0`) | Pairwise co-occurrence counts and average inter-event `delta_ms` for `(topic_a, topic_b)` pairs (`ed-state-client`, `ed-sdk` sequencing). |
| **`HydrationCoverageCalculator`** | `hydration_coverage.json` | `hydrated_model` envelopes (class/fallback flags, `field_count`) | Typed-model vs. generic-fallback counts and average `field_count` per `topic` (`ed-models` schema gap audit). |
| **`StatusFlagCoOccurrenceCalculator`** | `status_flags.json` | `Status` / `StatusTelemetry` `Flags` & `Flags2` integer bitmasks | Observed bit frequencies (bits `0..31`) and pairwise bit co-occurrence counts (`ed-state-client` mutex verification & `ed-sdk` state machines). |
| **`PayloadSizeAndDedupCalculator`** | `payload_stats.json` | Serialized `payload` byte length and canonical SHA-256 hash | Min/avg/max/p95 byte sizes and deduplication ratio (`unique / total`) per `topic` (`ed-transport` & `ed-sdk` wire sizing). |
| **`RuleOutcomeSummaryCalculator`** | `rule_outcomes.json` | `rule_outcome` (`DecisionDTO`) envelopes | Match/miss counts, total evaluations, and hit rate per `topic` / `rule_id` (`ed-rules` tuning). |
| **`SessionProgressionCalculator`** | `session_progression.json` | `FSDJump` (`JumpDist`), `Market`/`Cargo`, `Loadout`/`SwitchSuitLoadout` | Total jump count, cumulative `JumpDist`, and loadout/suit transition counts per capture (`ed-sdk` scenario modeling). |

## 3. Invariants & Constraints

1. **Zero I/O (`INV-HAR-CORE-01`):** All calculators reside under `src/ed_harness/core/calculators/` and use Python stdlib only (`collections`, `hashlib`, `json`, `math`, `typing`).
2. **Deterministic Output (`INV-EGR-DET-01`):** All output dictionaries and lists MUST use deterministic sorting (`sorted(...)`) so identical `HarnessEnvelope` inputs yield byte-identical JSON artifacts.
3. **Graceful Partial-Data Handling:** Missing fields or absent categories MUST return empty/zero summaries rather than raising exceptions (e.g., a capture with no `rule_outcome` envelopes emits `{"total_decisions": 0, "by_rule": {}}`).
4. **Optional Activation:** `FrequencyCalculator` and `PropertyInventoryCalculator` remain the default calculators on `CorpusBundleExporter`; callers opt into any subset of these six calculators (or an `extended_calculators()` helper) via `calculators=[...]`.
