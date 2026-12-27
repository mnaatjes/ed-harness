---
title: "ADR 0006: Prototype and Incubator Consumption Boundaries, Replay UX, and Enforcement"
tags: ["adr", "ed-harness", "prototypes", "incubator", "replay", "invariants", "boundaries"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0006: Prototype and Incubator Consumption Boundaries, Replay UX, and Enforcement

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

`ed-harness` is a standalone library and CLI package (`INV-HAR-PROTO-01`), while `ed-integration-smoke` houses both **Domain Prototypes** (`prototypes/` / `apps/`) and **Graduating Libraries** (`incubator/`). Without explicit consumer-side contracts, prototypes risk coupling domain logic to live network syncs or SQLite stores, and `incubator/` libraries risk leaking `ed-harness` adapter dependencies before graduating to standalone repositories.

## 2. Decision

### 2.1 `prototypes/` vs. `incubator/` Lifecycle & Access Matrix

`prototypes/` (experimental runnable apps) and `incubator/` (graduating reusable libraries) have distinct access levels when consuming `ed-harness`:

| `ed-harness` Surface | `prototypes/` (Experimental Apps) | `incubator/` (Graduating Libraries) |
| :--- | :--- | :--- |
| **Exported Bundles** (`facsimiles/*.jsonl`, `manifest.json`, etc.) | **Legal** | **Legal** (for `tests/` fixtures) |
| **Core Contracts** (`HarnessEnvelope`, `IngressPort`, `DataSinkPort`) | **Legal** | **Legal** (or zero runtime `ed-harness` dep) |
| **Replay Adapter** (`JsonlReplayIngressAdapter`) | **Legal** (wired in prototype CLI / `--replay`) | **Legal in `tests/` only** (never in `src/`) |
| **Live Adapters** (`EdTelemetryHttpIngressAdapter`, `SqliteSinkAdapter`, `OtlpSinkAdapter`) | **Legal in app CLI/entrypoint only** (illegal inside domain logic) | **Illegal** (libraries must never wire concrete transport/sink adapters) |
| **Internal `ed-harness` modules / `.local/` state** | **Illegal** | **Illegal** |

### 2.2 Replay UX & Workflows

Replay operates through three clean, decoupled interfaces:

1. **Automated `pytest` Tests:** Use `pytest` fixtures wrapping `JsonlReplayIngressAdapter(fixture_path)` or loading exported `facsimiles/*.jsonl` into memory (`tests/replay/` and downstream `ed-*` test suites).
2. **Prototypes (Single-Process Swap):** Prototypes accept `IngressPort` in their domain/use-case layer and toggle `--live` (`EdTelemetryHttpIngressAdapter` / `EdEventClientIngressAdapter`) vs. `--replay <file.jsonl>` (`JsonlReplayIngressAdapter`) at their CLI/entrypoint—no separate background server required.
3. **`ed-harness` CLI (`bootstrap/cli.py`):** Used for standalone pipeline tasks (`capture`, `replay <file.jsonl> --sink otlp`, `export <source_dir>`), not as a network server to feed prototypes.

### 2.3 Consumer-Side Enforcement in `ed-integration-smoke`

To enforce `INV-PROTO-ONEWAY-01` and `INV-PROTO-GRAD-01` and prevent prototypes from bypassing `IngressPort` with illegal live syncs:

1. **`.importlinter` Contracts:** Forbid prototype domain modules and `incubator/*/src/` from importing `ed_harness.adapters.*`, `ed_harness.bootstrap.*`, `sqlite3`, or `httpx`.
2. **AST Compliance Tests (`ed-integration-smoke/tests/architecture/`):** Verify prototype core modules accept `IngressPort` (not concrete live adapters or `.db` paths) and never instantiate live syncs outside their composition root.
3. **Mandatory Offline Replay Tests (`pytest`):** Every prototype in `prototypes/` must include an offline `pytest` test executing it via `JsonlReplayIngressAdapter` over a `.jsonl` fixture, ensuring CI fails immediately if any prototype attempts a live network call.

## 3. Consequences

* **Positive:** Clear separation between runnable prototype apps (`prototypes/`) and graduating libraries (`incubator/`), deterministic offline prototype testing, and zero `ed-harness` adapter leakage into `incubator/` packages.
* **Negative:** Requires adding matching `.importlinter` and AST rules inside `ed-integration-smoke` when it adopts `ed-harness`.
