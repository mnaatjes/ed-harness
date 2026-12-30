---
title: "Reference: CLI Commands, Python Facade API, and Canonical JSONL Schema"
tags: ["reference", "diataxis", "ed-harness", "cli", "api", "jsonl"]
created_at: "2026-12-27"
last_updated_at: "2026-12-30"
---

# Reference: CLI Commands, Python Facade API, and Canonical JSONL Schema

## 1. CLI Commands (`ed-harness`)

| Command | Required Flags | Optional Flags |
| :--- | :--- | :--- |
| `ed-harness capture` | At least one of `--out`, `--sqlite`, `--otlp` | `--url` (env `ED_TELEMETRY_URL`), `--api-key` (env `ED_TELEMETRY_API_KEY`), `--max-events` (default `100`) |
| `ed-harness export` | `--source-dir` | `--out` (default `.local/exports/corpus_bundle_<YYYYMMDD>`), `--compress` |
| `ed-harness replay` | `--file`, plus at least one of `--out`, `--sqlite`, `--otlp` | `--max-events`, `--speed`, `--max-gap` |
| `ed-harness help [topic]` | None | Prints root or subcommand help |

Global flags: `-V`/`--version`, `--json`, `--plain`, `-q`/`--quiet`, `-v`/`--verbose`, `--no-color`.

## 2. Python Facade (`ed_harness`)

* `HarnessEnvelope.now(category, topic, source, payload) -> HarnessEnvelope`
* `EnvelopeAnalyzerPort` & `AnalyzerOutput(metrics=(), findings=())`
* `AnalyzerSinkAdapter(analyzers, *, observability_sink=None, report_dir=None, regime="live", session_id=None, flush_interval_events=100)`
* `create_capture_pipeline(ingress, sink, *, max_events=None, install_signal_handlers=False) -> HarnessSupervisor`
* `create_multi_capture_pipeline(ingresses, sink, *, max_events_per_ingress=None) -> MultiHarnessSupervisor`
* `create_composite_sink(sinks=(), *, domain_sinks=(), observability_sinks=()) -> CompositeSinkAdapter`
* `open_replay(source_path, *, speed=None, max_gap_s=None) -> JsonlReplayIngressAdapter`
* `iter_envelopes(source_path, *, categories=None, sources=None) -> Iterator[HarnessEnvelope]`
* `export_corpus_bundle(source_dir, output_dir=None, *, compress=False, calculators=None) -> Path`

## 3. Canonical `HarnessEnvelope` JSONL Line Schema

Each line in `.jsonl` / `.jsonl.gz` written by `JsonlSinkAdapter` and read by `JsonlReplayIngressAdapter` has five keys:

```json
{
  "category": "raw_telemetry",
  "topic": "FSDJump",
  "timestamp_ns": 1735271700000000000,
  "source": "ed-telemetry",
  "payload": {"StarSystem": "Sol"}
}
```
