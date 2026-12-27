---
title: "Reference: CLI Commands, Python Facade API, and Canonical JSONL Schema"
tags: ["reference", "diataxis", "ed-harness", "cli", "api", "jsonl"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
---

# Reference: CLI Commands, Python Facade API, and Canonical JSONL Schema

## 1. CLI Commands (`ed-harness`)

| Command | Required Flags | Optional Flags |
| :--- | :--- | :--- |
| `ed-harness capture` | At least one of `--out`, `--sqlite`, `--otlp` | `--url` (env `ED_TELEMETRY_URL`), `--api-key` (env `ED_TELEMETRY_API_KEY`), `--max-events` (default `100`) |
| `ed-harness export` | `--source-dir` | `--out` (default `.local/exports/corpus_bundle_<YYYYMMDD>`), `--compress` |
| `ed-harness replay` | `--file`, plus at least one of `--out`, `--sqlite`, `--otlp` | `--max-events` |

## 2. Python Facade (`ed_harness`)

* `create_capture_pipeline(ingress, sink, *, max_events=None, install_signal_handlers=False) -> HarnessSupervisor`
* `HarnessSupervisor.start() -> int` / `await supervisor.run_async() -> int`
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
