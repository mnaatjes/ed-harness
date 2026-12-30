# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Added read-only MCP driving adapter (`src/ed_harness/adapters/driving/mcp_server.py`), `[mcp]` optional extra (`mcp>=1.2.0`), `ed-harness-mcp` stdio entrypoint, `CAPABILITY_MANIFEST`, offline unit tests (`tests/unit/test_mcp_server.py`), and `docs/reference/mcp_server.md` per `RFC 0033` (`#22`).

## [0.9.1] - 2026-12-30

### Added
- Aligned Agent & LLM context (`GEMINI.md`, `AGENTS.md`, `.agents/skills/verify-all/SKILL.md`, and `run-live-smoke-tests/SKILL.md`) per `RFC 0032` (`#20`, `#21`).

## [0.9.0] - 2026-12-30

### Added
- Aligned `ed-harness` CLI (`src/ed_harness/bootstrap/cli.py`, `cli_ui.py`) with `RFC 0031` (`CLI-01`–`CLI-10`): safe bare orientation, `help [topic]`, `-V`/`--version`, `--json`/`--plain`/`-q`/`-v`/`--no-color`, Rich UI primitives, and `main()` error boundary (`#19`).
- Added `[cli]` optional extra (`rich>=13.0.0`) and updated `docs/reference/cli_and_facade_api.md`.

## [0.8.1] - 2026-12-30

### Added
- Exported `__version__` in `ed_harness.__all__` (`FAC-01`) and added `tests/architecture/test_facade_invariants.py` (`FAC-01`, `FAC-10`, `#18`).

## [0.8.0] - 2026-12-29

### Added
- **Native `MetricRecord` & Decoupling (`ADR 0014`, `#16`, `#17`):**
  - Added frozen, slotted `MetricRecord` dataclass in `src/ed_harness/core/domain/metrics.py` implementing `MetricRecordDTO` with scalar/timestamp validation, and exported it from `ed_harness`.
  - Added unit tests in `tests/unit/test_metric_record.py` (`96 passed` offline).

### Removed
- Retired unused `src/ed_harness/adapters/driving/ed_rules_ingress.py` and `src/ed_harness/adapters/driving/monitor_bus_ingress.py` along with their unit tests (`#17`).

## [0.6.0] - 2026-12-29

### Added
- **Streaming Analyzer Port & Facade (`ADR 0012`, `SDD-002`, `RFC 0007`):**
  - Added `EnvelopeAnalyzerPort` (`src/ed_harness/core/ports/driven/analyzer_port.py`), `AnalyzerOutput(metrics, findings)`, and `HarnessEnvelope.now(...)` (`src/ed_harness/core/domain/envelope.py`).
  - Added `AnalyzerSinkAdapter` (`src/ed_harness/adapters/driven/analyzer_sink.py`) supporting `DataCategory` filtering, immediate `OtlpSinkAdapter` metric forwarding, live `*_findings.jsonl` streaming, periodic `flush()` `.json` snapshots, and idempotent `close()`.
  - Added `iter_envelopes(...)`, `open_replay(...)`, `create_composite_sink(...)`, and `create_multi_capture_pipeline(...)` (`MultiHarnessSupervisor`) and exported them on `ed_harness`.
  - Added `FakeEnvelopeAnalyzerAdapter` (`tests/doubles/fake_envelope_analyzer.py`) and offline unit tests (`tests/unit/test_analyzer_sink.py`, `90 passed, 2 deselected`).
  - Added Diátaxis docs: `docs/how-to/write_custom_envelope_analyzer.md`, updated `docs/reference/cli_and_facade_api.md` and `docs/explanation/two_stage_pipeline_and_boundaries.md`.

### Fixed
- Aligned `IngressPort` and `DataSinkPort` `TypeVar` variance with `HarnessEnvelope[T]` for strict `mypy` checks.

## [0.5.0] - 2026-12-29

### Added
- Codified sink data-category invariants and enforcement gaps in [RFC 0006](architecture/rfcs/0006_sink_invariants_and_enforcement_gaps.md) and [ADR 0011](architecture/adr/0011_sink_invariants_and_enforcement.md).
- Added negative runtime guard tests (`OtlpSinkAdapter` and `SqliteSinkAdapter`), read-only replay test (`JsonlReplayIngressAdapter`), and `INV-HAR-CORE-01` zero-fleet-dependency check in `tests/architecture/test_harness_invariants.py`.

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
