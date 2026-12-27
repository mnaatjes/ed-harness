---
title: "Explanation: Two-Stage Pipeline and Dependency Boundaries"
tags: ["explanation", "diataxis", "ed-harness", "architecture", "hexagonal"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
---

# Explanation: Two-Stage Pipeline and Dependency Boundaries

## 1. Why Stage 1 (Live) Is Separated from Stage 2 (Bundle Export)

* **Stage 1 (`IngressPort → DataSinkPort`):** Appends `HarnessEnvelope` records line-by-line (`JsonlSinkAdapter`, `SqliteSinkAdapter`) or streams scalar `MetricRecord`s (`OtlpSinkAdapter`). Keeping Stage 1 append-only ensures minimal latency and zero risk of dropping live events.
* **Stage 2 (`BundleExportPort`):** Runs offline/post-run against saved captures (`?mode=ro`). Deduplicating payloads, computing cross-event ranges (`frequencies.json`, `property_inventory.json`), redacting secrets, and computing SHA-256 checksums require scanning the whole dataset.

## 2. Why `ed-harness` Stays Dependency-Minimal

* **Zero external deps in base wheel (`INV-HAR-WHEEL-01`):** Optional backends (`[otel]`, `[parquet]`) are lazy-loaded extras, and interactive TUIs/prototypes live in `ed-integration-smoke`.
* **Observability separation (`INV-PORT-OTLP-SCOPE-01`):** Scalar timings/counts route to `OtlpSinkAdapter` (Grafana/OTel), while nested domain payloads stay in JSONL/SQLite/Parquet.
