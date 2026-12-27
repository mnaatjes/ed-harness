---
title: "Quickstart: Capture, Export, and Replay with ed-harness"
tags: ["tutorial", "diataxis", "ed-harness", "quickstart", "cli", "replay"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
---

# Quickstart: Capture, Export, and Replay with `ed-harness`

This tutorial walks through capturing live events, exporting a portable bundle, and replaying those events offline in `pytest`.

## 1. Capture Live Telemetry

Start `ed-telemetry`, then run `ed-harness capture` to save raw events to JSONL:

```bash
uv run ed-harness capture \
  --url http://localhost:8080 \
  --out .local/captures/session.jsonl \
  --max-events 25
```

## 2. Export a Portable Corpus Bundle

Distill the captured JSONL into a deduplicated, redacted Stage 2 bundle:

```bash
uv run ed-harness export --source-dir .local/captures
```

This writes `manifest.json`, `frequencies.json`, `property_inventory.json`, and `facsimiles/*.jsonl` under `.local/exports/corpus_bundle_<YYYYMMDD>/`.

## 3. Replay Offline in `pytest`

Use the built-in `pytest11` fixtures in any test file without extra setup:

```python
import asyncio
from pathlib import Path
from ed_harness import create_capture_pipeline


def test_replay_session(make_replay_ingress, recording_sink) -> None:
    ingress = make_replay_ingress(Path(".local/captures/session.jsonl"))
    count = asyncio.run(create_capture_pipeline(ingress, recording_sink).run_async())
    assert count > 0
```
