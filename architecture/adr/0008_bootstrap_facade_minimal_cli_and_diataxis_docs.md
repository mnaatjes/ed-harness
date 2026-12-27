---
title: "ADR 0008: Bootstrap Python Facade, Minimal 3-Command CLI, and Diátaxis Documentation"
tags: ["adr", "ed-harness", "bootstrap", "facade", "cli", "diataxis", "docs"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0008: Bootstrap Python Facade, Minimal 3-Command CLI, and Diátaxis Documentation

* **Status:** Accepted
* **Date:** 2026-12-27
* **Deciders:** `@mnaatjes`
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0003_ingress_adapters_and_canonical_jsonl_schema.md`
  * `architecture/adr/0004_driven_sink_adapters_and_tooling.md`
  * `architecture/adr/0005_corpus_bundle_exporter_and_calculator_protocol.md`
  * `architecture/adr/0006_prototype_and_incubator_consumption_boundaries.md`
  * `architecture/adr/0007_live_smoke_suite_architecture_and_invariants.md`

## 1. Context and Problem Statement

`ed-harness` has completed its core domain (`HarnessEnvelope`), ports (`IngressPort`, `DataSinkPort`, `BundleExportPort`, `BundleCalculatorPort`), 6 ingress adapters, 5 sink adapters, Stage 2 `CorpusBundleExporter`, `pytest11` plugin, and `tests/smoke/` preflight.

Currently, `src/ed_harness/bootstrap/cli.py` and `supervisor.py` are stubs. Because `ed-integration-smoke` owns interactive TUIs and domain prototypes, `ed-harness` does **not** need a multi-worker process supervisor or Rich/Textual UI (`INV-HAR-WHEEL-01`). It needs only a clean Python composition-root facade/factory and a minimal stdlib-only 3-command CLI.

## 2. Decision

### 2.1 Clean Python Facade & Factory (`ed_harness.bootstrap`)

Provide a lightweight composition-root facade (`HarnessRunner` / `create_capture_pipeline(...)` in `bootstrap/supervisor.py` and re-exported at `ed_harness.__init__`):

1. **`create_capture_pipeline(ingress, sink, *, max_events=None)`:** Wires any `IngressPort` to any `DataSinkPort` via `ExecuteStreamCaptureUseCase`, returning a runnable pipeline handle.
2. **`HarnessSupervisor`:** Thin async lifecycle wrapper handling `SIGINT`/`SIGTERM` graceful shutdown (`await ingress.close()`, `sink.flush()`, `sink.close()`), with zero subprocess spawning.
3. **`export_corpus_bundle(source_dir, output_dir=None, *, compress=False, calculators=None)`:** Convenience helper wrapping `CorpusBundleExporter` and `default_export_dir()`.

### 2.2 Minimal 3-Command Stdlib CLI (`ed_harness.bootstrap.cli`)

Register `ed-harness = "ed_harness.bootstrap.cli:main"` in `pyproject.toml` (`[project.scripts]`) using Python stdlib **`argparse`** (zero `typer`/`click`/`rich` dependency in base wheel per `INV-HAR-WHEEL-01`), exposing strictly three subcommands:

1. **`ed-harness capture`:** Tap a live source (`--source telemetry|...`, `--url`, `--api-key`, `--out <path.jsonl>`, `--sqlite <path.db>`, `--otlp <endpoint>`, `--max-events`) into `CompositeSinkAdapter`.
2. **`ed-harness export`:** Run Stage 2 `CorpusBundleExporter` (`--source-dir`, `--out` defaulting to `.local/exports/corpus_bundle_<YYYYMMDD>`, `--compress`).
3. **`ed-harness replay`:** Stream a saved `.jsonl`/`.jsonl.gz` via `JsonlReplayIngressAdapter` into a sink (`--file`, `--sqlite`, `--otlp`, `--max-events`) for ad-hoc inspection or pushing captures into Grafana/OTel.

### 2.3 Required User-Facing Diátaxis Documentation (`docs/`)

Once the facade and CLI are implemented, the following Diátaxis documents are required for end-users of `ed-harness`:

| Quadrant | File | Purpose |
| :--- | :--- | :--- |
| **Tutorials** | `docs/tutorials/quickstart_capture_and_replay.md` | Step-by-step walkthrough: capture live events → export a bundle → replay offline in `pytest`. |
| **How-To** | `docs/how-to/consume_ed_harness_and_replay.md` *(done)* | App vs. library consumption, `pytest11` fixtures, and `tests/replay/` scope. |
| **How-To** | `docs/how-to/run_live_smoke_tests.md` *(done)* | Running `@pytest.mark.smoke` against live `ed-telemetry`. |
| **How-To** | `docs/how-to/write_custom_bundle_calculator.md` | Implementing and injecting a custom `BundleCalculatorPort`. |
| **Reference** | `docs/reference/cli_and_facade_api.md` | Exact CLI flags (`capture`, `export`, `replay`), Python facade signatures, and `HarnessEnvelope` JSONL schema. |
| **Explanation** | `docs/explanation/two_stage_pipeline_and_boundaries.md` | Why Stage 1 (live append/OTLP) is separated from Stage 2 (offline bundle export) and why `ed-harness` stays dependency-minimal. |

## 3. Consequences

* **Positive:** Base `ed-harness` wheel remains zero-external-dependency (`argparse`, stdlib `asyncio`/`signal`), while providing both a clean Python API and a complete 3-command CLI.
* **Negative:** None; interactive TUIs and complex multi-app orchestration remain cleanly isolated in `ed-integration-smoke`.
