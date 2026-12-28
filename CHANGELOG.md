# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.4.0] - 2026-12-28

### Added
- Instrumented `OtlpSinkAdapter` (`record_capture()`) and `CompositeSinkAdapter.write()` to emit OTLP capture throughput (`ed_harness_capture_envelopes`), error (`ed_harness_capture_errors`), and write-latency (`ed_harness_capture_latency_ms`) metrics while preserving `INV-PORT-OTLP-SCOPE-01` ([ADR 0010](architecture/adr/0010_otlp_capture_pipeline_metrics.md)).
- Added `test_composite_sink_records_capture_metrics_and_errors` in `tests/unit/test_sink_adapters.py` (`79 passed, 2 deselected` offline).

## [0.3.1] - 2026-12-27

### Fixed
- Wired `ed-harness capture` to continuous stdlib SSE streaming (`stream_telemetry_sse()` on `GET /api/v1/stream`) instead of bounded one-shot `/api/v1/events/query`, so live capture sessions stay open until `SIGINT`/`SIGTERM` or `--max-events` ([ADR 0009](architecture/adr/0009_live_sse_capture_streaming.md)).
- Added unit tests in `tests/unit/test_cli_capture_sse.py` (`78 passed, 2 deselected` offline).

## [0.3.0] - 2026-12-27

### Added
- **Session Metadata:**
  - Antigravity Conversation UUID: `f59bff65-2416-44ed-a091-8666cd4fcd7f`
- **Extended Stage 2 Calculators (`RFC 0005`):**
  - Implemented six pure, zero-I/O `BundleCalculatorPort` calculators in `src/ed_harness/core/calculators/extended.py`: `CoOccurrenceCalculator`, `HydrationCoverageCalculator`, `StatusFlagCoOccurrenceCalculator`, `PayloadSizeAndDedupCalculator`, `RuleOutcomeSummaryCalculator`, `SessionProgressionCalculator`, and `extended_calculators()`.
  - Added 6 offline unit tests in `tests/unit/test_extended_calculators.py` (`76 passed, 2 deselected` offline).

## [0.2.0] - 2026-12-27

### Added
- **Session Metadata:**
  - Antigravity Conversation UUID: `f59bff65-2416-44ed-a091-8666cd4fcd7f`
- **Architecture & Governance (`architecture/`):**
  - Authored `RFC 0001`–`0003`, `SDD-001`, and `ADR 0001`–`0008` establishing standalone `ed-harness` hexagonal boundaries, canonical data-flow types/gates, invariant catalog, tooling specs, `CorpusBundleExporter`, `pytest11` replay fixtures, `tests/smoke/` governance, and bootstrap facade/CLI.
- **Core Domain, Ports & Calculators (`src/ed_harness/core/`):**
  - Implemented `HarnessEnvelope[T]` with `__post_init__` domain guards (`category`, `topic`, `source`, non-bool `timestamp_ns`), `IngressPort[T]`, `DataSinkPort[T]`, `BundleExportPort`, `BundleCalculatorPort`, and `ExecuteStreamCaptureUseCase`.
  - Implemented built-in zero-I/O calculators `FrequencyCalculator` (`frequencies.json`) and `PropertyInventoryCalculator` (`property_inventory.json`, `INV-EXP-CAP-01`).
- **Driving Ingress Adapters (`src/ed_harness/adapters/driving/`):**
  - Implemented `EdTelemetryHttpIngressAdapter`, `EdEventClientIngressAdapter`, `MonitorBusIngressAdapter`, `EdRulesIngressAdapter`, `EdStateClientIngressAdapter`, and `JsonlReplayIngressAdapter` (`.jsonl` / `.jsonl.gz`) sharing the canonical `HarnessEnvelope` JSONL line schema.
- **Driven Sink Adapters & Stage 2 Exporter (`src/ed_harness/adapters/`):**
  - Implemented `JsonlSinkAdapter`, `CompositeSinkAdapter` (category-aware fault-isolated fan-out, `INV-PORT-FAILSAFE-01`), `SqliteSinkAdapter` (WAL-mode staging, `INV-SNK-SQLITE-01`), `OtlpSinkAdapter` (lazy `[otel]` extra, `INV-PORT-OTLP-SCOPE-01`), `ParquetSinkAdapter` (lazy `[parquet]` extra), and `CorpusBundleExporter` (read-only `?mode=ro`, redaction, deduplication, SHA-256 `manifest.json`).
- **Testing Plugin, Smoke Preflight & Quality Gates (`src/ed_harness/testing/`, `tests/`):**
  - Registered `ed_harness` `pytest11` plugin (`make_replay_ingress`, `load_replay_envelopes`, `recording_sink`, `make_envelope`, `make_bundle_exporter`, `recording_otlp_emitter`) and `tests/smoke/` fail-fast preflight (`SmokeConfig`, `check_telemetry_preflight`).
  - Configured 8 `.importlinter` contracts and AST invariant checks (`70 passed, 2 deselected` offline; `mypy` 0 issues across 52 files).
- **Bootstrap Facade, CLI & Diátaxis Docs (`src/ed_harness/bootstrap/`, `docs/`):**
  - Implemented `create_capture_pipeline()`, `HarnessSupervisor`, `export_corpus_bundle()`, and stdlib 3-command CLI (`ed-harness capture|export|replay`).
  - Authored Diátaxis documentation across `tutorials/`, `how-to/`, `reference/`, and `explanation/`.
