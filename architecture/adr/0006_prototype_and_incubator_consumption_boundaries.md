---
title: "ADR 0006: ed-harness Consumer Boundary Protections, Replay UX, and Diátaxis Guidance"
tags: ["adr", "ed-harness", "boundaries", "replay", "invariants", "diataxis", "guards"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0006: `ed-harness` Consumer Boundary Protections, Replay UX, and Diátaxis Guidance

* **Status:** Accepted
* **Date:** 2026-12-27
* **Deciders:** `@mnaatjes`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0003_ingress_adapters_and_canonical_jsonl_schema.md`
  * `architecture/adr/0005_corpus_bundle_exporter_and_calculator_protocol.md`
  * `architecture/rfcs/0002_ed_harness_standalone_package_architecture.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

## 1. Context and Problem Statement

`ed-harness` is a standalone library and CLI package (`INV-HAR-PROTO-01`). Consuming packages—such as experimental applications or graduating libraries—may integrate `ed-harness` for stream capture, offline replay, or portable bundle consumption.

Because `ed-harness` must **not** dictate or enforce internal structure inside external repositories, all structural protections against misuse must live **inside `ed-harness` itself**. Any consumer-side usage conventions that cannot be enforced structurally by `ed-harness` must be articulated in `ed-harness`'s Diátaxis documentation (`docs/`).

## 2. Decision

### 2.1 `ed-harness` Self-Enforced Boundary Protections

`ed-harness` enforces safe consumption at its own package boundary through five internal mechanisms:

1. **Controlled Public API (`ed_harness/__init__.py` `__all__`):** Expose only safe, stable contracts (`HarnessEnvelope`, `IngressPort`, `DataSinkPort`, `BundleExportPort`, `BundleCalculatorPort`, `ExecuteStreamCaptureUseCase`, and replay/export entrypoints) rather than internal helpers.
2. **Self-Validating Domain Guards (`HarnessEnvelope.__post_init__`):** Reject empty `topic`/`source`, negative or boolean `timestamp_ns`, and invalid `category` values before any record enters the pipeline.
3. **Sink Runtime & Type Gates (`write()`):**
   * `OtlpSinkAdapter` rejects non-`observability_metric` envelopes (`INV-PORT-OTLP-SCOPE-01`).
   * `SqliteSinkAdapter` rejects `observability_metric` envelopes (`INV-SNK-SQLITE-01`).
4. **Read-Only & Redaction Guards (`CorpusBundleExporter`):** Open SQLite sources strictly with `?mode=ro` (`INV-EGR-RO-01`) and scrub secrets, local hostnames, and `/home/...` paths (`INV-EGR-REDACT-01`) regardless of caller configuration.
5. **Explicit Opt-In for Live Adapters:** Require explicit stream factories or endpoints when instantiating live ingress/sink adapters so consumers cannot accidentally trigger live network I/O during offline runs.

### 2.2 Replay UX, Built-In `pytest11` Fixtures, and Workflows

`ed-harness` exposes three decoupled replay and testing interfaces for consumers:

1. **Zero-Boilerplate `pytest11` Plugin (`ed_harness.testing.pytest_plugin`):** Registered in `pyproject.toml` under `[project.entry-points."pytest11"]` (keeping `pytest` out of base runtime dependencies per `INV-HAR-WHEEL-01`). Any consumer with `ed-harness` installed automatically receives five fixtures:
   * **`make_replay_ingress(path)` / `load_replay_envelopes(path)`:** Streams or loads `.jsonl` / `.jsonl.gz` / `facsimiles/*.jsonl` offline.
   * **`recording_sink`:** In-memory `DataSinkPort` (`.written`, `.flushed`, `.closed`) with zero disk I/O.
   * **`make_envelope(**overrides)`:** Factory creating valid `HarnessEnvelope`s with sensible defaults.
   * **`make_bundle_exporter(source_dir, ...)`:** Runs `CorpusBundleExporter` into `tmp_path` for testing bundle consumers.
   * **`recording_otlp_emitter`:** In-memory emitter double for `OtlpSinkAdapter(emitter=...)` without an OTel collector.
2. **Single-Process Application Swap:** Consumers program against `IngressPort` and toggle between a live ingress adapter and `JsonlReplayIngressAdapter` at their own entrypoint—no separate background server required.
3. **`ed-harness` CLI (`bootstrap/cli.py`):** Provides standalone pipeline commands (`capture`, `replay`, `export`), not a network server for external apps.

### 2.3 Diátaxis Consumer Guidance (`docs/`)

Usage patterns that lie outside `ed-harness`'s structural control (such as how experimental apps vs. graduating libraries should structure their own entrypoints, avoid live adapter imports in library code, and write offline replay tests) are documented in `ed-harness`'s Diátaxis documentation under `docs/how-to/` rather than enforced across repository boundaries.

### 2.4 `tests/replay/` Governance: Structural Invariants & Diátaxis Rules

To prevent `tests/replay/` from becoming a dumping ground for exploratory scripts or live network calls, `ed-harness` enforces three structural invariants in `tests/architecture/test_harness_invariants.py`:

| ID | Rule | Enforcement Mechanism |
| :--- | :--- | :--- |
| **`INV-RPL-OFFLINE-01`** | **Zero Live Network Imports:** `tests/replay/**/*.py` MUST NOT import live network clients or live ingress/sink adapters (`httpx`, `requests`, `urllib.request`, `ed_telemetry_ingress`, `event_client_ingress`, `monitor_bus_ingress`, `ed_state_client_ingress`, `otlp_sink`). Only `JsonlReplayIngressAdapter` (or `ed_harness.testing` fixtures) may drive replay tests. | AST import check in `test_harness_invariants.py` |
| **`INV-RPL-ASSERT-01`** | **Pass/Fail Assertions Required:** Every `test_*` function in `tests/replay/` MUST contain at least one `assert` or `pytest.raises` statement (blocking silent data-dumping scripts from masquerading as tests). | AST function-body check in `test_harness_invariants.py` |
| **`INV-RPL-NO-AD-HOC-01`** | **No Exploratory Analysis / UI Libs:** `tests/replay/**/*.py` MUST NOT import exploratory/plotting/UI packages (`duckdb`, `matplotlib`, `polars`, `pandas`, `rich`, `textual`). | AST import check in `test_harness_invariants.py` |

Rules articulated in **Diátaxis `docs/how-to/`** (not structurally enforceable by AST alone):

* **What DOES belong in `tests/replay/`:** End-to-end pipeline regression tests (`JsonlReplayIngressAdapter → UseCase → Sink(s)`), ordering/serialization parity checks, and deterministic software-contract audits over bounded `.jsonl` / `.jsonl.gz` fixtures.
* **What does NOT belong in `tests/replay/`:** Ad-hoc gameplay queries (e.g., filtering star systems by time range), exploratory statistics, live `ed-telemetry` calls (`tests/smoke/`), or repeatable bundle metrics (`BundleCalculatorPort`).

## 3. Consequences

* **Positive:** `ed-harness` remains 100% self-contained and enforces its own invariants at runtime and static-check time without prescribing internal tests or layouts for external repositories.
* **Negative:** Consumer-side discipline (such as keeping concrete adapter imports out of external library code) relies on each consumer's own architecture and `ed-harness`'s Diátaxis guides.
