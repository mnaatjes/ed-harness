---
title: "RFC 0006: Facade Calculator Registry and Lookup Helper"
tags: ["rfc", "ed-harness", "facade", "calculators", "ux"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "draft"
---

# RFC 0006: Facade Calculator Registry and Lookup Helper

* **Status:** Draft
* **Date:** 2026-12-27
* **Author:** `@mnaatjes`
* **References:**
  * `architecture/rfcs/0005_extended_bundle_calculators_architecture.md`

---

## 1. Context and Problem Statement

Downstream consumers of `ed-harness` (such as `ed-integration-smoke`'s `scripts/session.py` + `bundles.yaml`) currently must import all 8 calculator classes individually from `ed_harness.core.calculators` and maintain a local name-to-class mapping. Whenever `ed-harness` adds a new `BundleCalculatorPort` implementation, every consumer must update its local mapping.

---

## 2. Proposal

Expose a read-only calculator registry and lookup helper on the top-level `ed_harness` facade:

1. **`CALCULATOR_REGISTRY: Mapping[str, type[BundleCalculatorPort]]`:** Maps canonical calculator names (`CoOccurrenceCalculator`, `FrequencyCalculator`, `HydrationCoverageCalculator`, `PayloadSizeAndDedupCalculator`, `PropertyInventoryCalculator`, `RuleOutcomeSummaryCalculator`, `SessionProgressionCalculator`, `StatusFlagCoOccurrenceCalculator`) to their classes.
2. **`get_calculator(name: str) -> BundleCalculatorPort`:** Instantiates and returns the named calculator, raising `KeyError` or `ValueError` with valid names if unknown.
3. **`list_calculators() -> tuple[str, ...]`:** Returns sorted canonical calculator names.

---

## 3. Next Steps

1. Review and approve RFC 0006.
2. Implement `CALCULATOR_REGISTRY`, `get_calculator()`, and `list_calculators()` in `ed_harness` with unit tests in `tests/unit/` and bump minor (`v0.4.0`).
