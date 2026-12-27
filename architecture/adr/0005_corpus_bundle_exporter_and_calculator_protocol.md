---
title: "ADR 0005: CorpusBundleExporter, Pluggable BundleCalculatorPort, and Export Invariants"
tags: ["adr", "ed-harness", "export", "bundle", "calculator", "invariants", "pytest"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0005: `CorpusBundleExporter`, Pluggable `BundleCalculatorPort`, and Export Invariants

* **Status:** Accepted
* **Date:** 2026-12-27
* **Deciders:** `@mnaatjes`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0003_ingress_adapters_and_canonical_jsonl_schema.md`
  * `architecture/adr/0004_driven_sink_adapters_and_tooling.md`
  * `architecture/rfcs/0001_harness_ports_and_sink_adapters_architecture.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

## 1. Context and Problem Statement

Stage 1 live capture (`JsonlSinkAdapter`, `SqliteSinkAdapter`) accumulates raw `HarnessEnvelope` records. Downstream consumers (`ed-models`, `ed-state-client`, `ed-schema`, `ed-sdk`, and CI) require a Stage 2 offline packager (`CorpusBundleExporter` implementing `BundleExportPort`) that distills those captures into compact, secret-free, deterministic bundles without coupling bundle math to file/SQLite I/O.

## 2. Decision

### 2.1 Pluggable `BundleCalculatorPort` (Scalable Core Calculations)

Instead of hardcoding calculations inside `CorpusBundleExporter`, cross-dataset aggregations are modeled as a **pure, zero-I/O protocol** in `ed_harness.core`:

```python
class BundleCalculatorPort(DrivenPort, Protocol):
    @property
    def artifact_name(self) -> str: ...
    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]: ...
```

Default pure calculators in `ed_harness.core.use_cases` (or `core/calculators/`):

1. **`FrequencyCalculator`** (`artifact_name = "frequencies.json"`): Counts by `(category, topic)` and inter-event timing distributions (`avg_delta_ms` from `timestamp_ns`).
2. **`PropertyInventoryCalculator`** (`artifact_name = "property_inventory.json"`): Observed JSON keys, types, numeric `min`/`max` ranges, and bounded distinct value sets (`<= 50` examples per field).

`CorpusBundleExporter` accepts `calculators: Sequence[BundleCalculatorPort] | None = None` (defaulting to `[FrequencyCalculator(), PropertyInventoryCalculator()]`), enabling new calculations to be added, removed, or swapped without modifying I/O code.

### 2.2 Output Location & Staging Rules

* **Explicit `output_dir` Parameter:** `BundleExportPort.export(output_dir: str) -> str` always writes to the caller-specified `output_dir`.
* **Default Local Staging (Runner/CLI):** When omitted at the CLI/runner level, output defaults to a **gitignored `.local/exports/corpus_bundle_<YYYYMMDD>/`** directory—never a tracked `data/` directory inside `ed-harness`.

### 2.3 Output Formats & Self-Describing `manifest.json`

* **Default Format (`JSON` + `JSONL`):**
  * `manifest.json` — Self-describing bundle metadata (`ed_harness` version, source counts, active calculator names, and sorted SHA-256 checksums for every exported file). No separate central run registry database is maintained.
  * `<artifact_name>` (e.g., `frequencies.json`, `property_inventory.json`) — Sorted-key JSON outputs from injected `BundleCalculatorPort` instances.
  * `facsimiles/<topic>.jsonl` — Deduplicated, redacted representative `HarnessEnvelope` payloads.
* **Optional Compression:** `CorpusBundleExporter(..., compress: bool = False)` writes `facsimiles/<topic>.jsonl.gz` when enabled.
* **No Parquet / SQLite Bundle Output:** Exported bundles are strictly `JSON` + `JSONL` (`.jsonl.gz` optional) to remain compact, diffable, human-readable, and zero-dependency for `pytest` and CI.

### 2.4 Enforced Invariants

| ID | Rule | Enforcement Mechanism |
| :--- | :--- | :--- |
| **`INV-EGR-STAGE2-01`** | Stage 2 exporter stays outside `ed_harness.core` and live streaming path. | `.importlinter` (`stage2_export_isolation`) |
| **`INV-EGR-RO-01`** | Source `.jsonl` / `.jsonl.gz` / `.db` (`?mode=ro`) stores are read-only and never mutated or pruned. | Unit test verifying source mtime/checksums unchanged + `?mode=ro` SQLite URI |
| **`INV-EGR-REDACT-01`** | Sensitive keys (`*api_key*`, `*token*`, `*secret*`, `password`) and local hostnames / `/home/...` paths are redacted or normalized. | Unit test asserting zero secret/host leakage in `facsimiles/` and `property_inventory.json` |
| **`INV-EGR-DET-01`** | Identical source inputs produce byte-identical bundles and matching SHA-256 `manifest.json` checksums. | Determinism unit test comparing two independent exports |
| **`INV-EXP-CAP-01`** | Distinct example value lists in `property_inventory.json` are capped (`<= 50` per property) to bound cardinality. | Unit test with >100 distinct values verifying cap `<= 50` |

## 3. Required `pytest` Test Suite (`tests/unit/test_corpus_bundle_exporter.py`)

Implementation of `CorpusBundleExporter` and `BundleCalculatorPort` must include offline `pytest` coverage for:

1. **Read-Only Ingestion (`INV-EGR-RO-01`):** Exporting from both `.jsonl`/`.jsonl.gz` and `SqliteSinkAdapter` `.db` leaves source files byte-unchanged.
2. **Deduplication & Facsimiles:** Duplicate payloads collapse to one representative facsimile per unique payload hash.
3. **Redaction (`INV-EGR-REDACT-01`):** Keys matching `*api_key*`/`*token*`/`*secret*`/`password` and local URLs/paths are scrubbed.
4. **Cardinality Cap (`INV-EXP-CAP-01`):** `PropertyInventoryCalculator` caps distinct examples at `<= 50` while computing accurate numeric `min`/`max`.
5. **Determinism & Checksums (`INV-EGR-DET-01`):** Two exports of identical inputs produce identical SHA-256 hashes in `manifest.json`, and every listed checksum matches the file on disk.
6. **Optional `.jsonl.gz` Compression:** `compress=True` emits valid `facsimiles/<topic>.jsonl.gz` readable by `JsonlReplayIngressAdapter`.
7. **Pluggable Calculator Injection:** Injecting a custom `BundleCalculatorPort` produces its custom JSON artifact and records it in `manifest.json`.
8. **Boundary Compliance:** `tests/architecture/test_boundaries.py` and `test_harness_invariants.py` continue to pass (`BundleExportPort`, `BundleCalculatorPort` test doubles in `tests/doubles/`).

## 4. Consequences

* **Positive:** Decouples bundle math from I/O, keeps exported bundles portable and zero-dependency, and prevents secret/hostname leakage across `ed-*` repositories.
* **Negative:** None; adding new bundle metrics only requires implementing `BundleCalculatorPort`.
