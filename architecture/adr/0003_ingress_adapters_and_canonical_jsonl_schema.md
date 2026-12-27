---
title: "ADR 0003: Driving Ingress Adapters and Canonical HarnessEnvelope JSONL Schema"
tags: ["adr", "ed-harness", "ingress", "jsonl", "replay", "schema", "adapters"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
status: "accepted"
---

# ADR 0003: Driving Ingress Adapters and Canonical `HarnessEnvelope` JSONL Schema

* **Status:** Accepted
* **Date:** 2026-12-27
* **Deciders:** `@mnaatjes`
* **Supersedes:** `ed-integration-smoke` PR #47 (RFC 0015 legacy SQLite scraper)
* **References:**
  * `architecture/adr/0001_ed_harness_standalone_scaffold_and_invariants.md`
  * `architecture/adr/0002_ed_harness_scaffold_hardening_and_template_cleanup.md`
  * `architecture/rfcs/0001_harness_ports_and_sink_adapters_architecture.md`
  * `architecture/rfcs/0003_ed_harness_architectural_invariants_catalog.md`

## 1. Context and Problem Statement

`ed-harness` requires a complete, approved set of Driving Ingress Adapters implementing `IngressPort[T]` across all four data categories (`raw_telemetry`, `hydrated_model`, `rule_outcome`, `observability_metric`), plus offline replay.

Previously, `ed-integration-smoke` PR #47 (RFC 0015) defined corpus export and replay against `ed-smoke-harness`'s legacy SQLite schemas (`corpus_cache.db`, `diagnostics.db`). Because `ed-harness` replaces those schemas with `HarnessEnvelope[T]` streams, `JsonlSinkAdapter` and `JsonlReplayIngressAdapter` require a single canonical JSONL line schema independent of SQLite.

## 2. Decision

### 2.1 Approved Driving Ingress Adapters (`src/ed_harness/adapters/driving/`)

All six driving ingress adapters implement `IngressPort[T]` and normalize upstream data into `HarnessEnvelope[T]`:

| Adapter | File | Category | Payload Type | Upstream Source |
| :--- | :--- | :--- | :--- | :--- |
| **`EdTelemetryHttpIngressAdapter`** | `ed_telemetry_ingress.py` | `raw_telemetry` | `RawPayload` | `ed-telemetry` REST/SSE (`/api/v1/stream`, `/api/v1/events/query`) |
| **`EdEventClientIngressAdapter`** | `event_client_ingress.py` | `hydrated_model` | `HydratedModelDTO` | `ed-event-client` (`EliteEventClient`) |
| **`MonitorBusIngressAdapter`** | `monitor_bus_ingress.py` | `observability_metric` | `MetricRecordDTO` | `ed-monitor` (`MonitorBus`) / `ed-probes` |
| **`EdRulesIngressAdapter`** | `ed_rules_ingress.py` | `rule_outcome` | `DecisionDTO` | `ed-rules` (`DecisionObserver` callback → bounded async queue) |
| **`EdStateClientIngressAdapter`** | `ed_state_client_ingress.py` | `hydrated_model` | `HydratedModelDTO` | `ed-state-client` (`GameState` snapshots on-change/poll) |
| **`JsonlReplayIngressAdapter`** | `jsonl_replay_ingress.py` | All 4 categories | `AnyHarnessEnvelope` | Saved `.jsonl` / `.jsonl.zst` files (offline replay) |

### 2.2 Canonical `HarnessEnvelope` JSONL Line Schema

`JsonlSinkAdapter` (write) and `JsonlReplayIngressAdapter` (read) share one canonical, self-contained JSONL line schema (one UTF-8 JSON object per line):

```json
{
  "category": "raw_telemetry | hydrated_model | rule_outcome | observability_metric",
  "topic": "journal",
  "timestamp_ns": 1735271700000000000,
  "source": "ed-telemetry",
  "payload": {}
}
```

* **Required Keys:** `category` (`DataCategory`), `topic` (non-empty `str`), `timestamp_ns` (non-negative `int`), `source` (non-empty `str`), and `payload` (`dict` or JSON-serialized model/decision/metric).
* **Parity Guarantee (`INV-ING-PARITY-01`):** `JsonlReplayIngressAdapter` deserializes each line directly into `HarnessEnvelope`, producing the identical carrier structure as live ingress adapters without SQLite or network dependencies.
* **RFC 0015 Supersession:** Legacy SQLite-based RFC 0015 (`ed-integration-smoke` PR #47) is deprecated; Stage 2 `CorpusBundleExporter` (`BundleExportPort`) will read canonical `HarnessEnvelope` `.jsonl` files directly.

## 3. Consequences

* **Positive:** `JsonlReplayIngressAdapter` and `JsonlSinkAdapter` form a closed, round-trip portable loop with zero SQLite dependency; all `ed-*` data sources (`ed-telemetry`, `ed-event-client`, `ed-state-client`, `ed-rules`, `ed-monitor`) have a codified ingress adapter.
* **Negative:** Legacy `.local/db/*.db` captures in `ed-integration-smoke` require a one-off conversion if replayed through `ed-harness`.
