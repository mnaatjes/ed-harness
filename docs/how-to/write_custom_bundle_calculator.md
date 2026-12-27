---
title: "How to Write a Custom BundleCalculatorPort"
tags: ["how-to", "diataxis", "ed-harness", "calculator", "export"]
created_at: "2026-12-27"
last_updated_at: "2026-12-27"
---

# How to Write a Custom `BundleCalculatorPort`

`CorpusBundleExporter` computes summary JSON artifacts using pluggable `BundleCalculatorPort` implementations.

## 1. Implement the Protocol

Create a pure, zero-I/O class with `artifact_name` and `compute(envelopes)`:

```python
from collections.abc import Iterable
from typing import Any
from ed_harness import HarnessEnvelope


class TopicCountCalculator:
    artifact_name: str = "topic_counts.json"

    def compute(self, envelopes: Iterable[HarnessEnvelope[Any]]) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for env in envelopes:
            counts[env.topic] = counts.get(env.topic, 0) + 1
        return {"topics": dict(sorted(counts.items()))}
```

## 2. Inject Into `export_corpus_bundle()`

Pass your calculator list to `export_corpus_bundle()` (or `CorpusBundleExporter`) without modifying Stage 1 sinks:

```python
from ed_harness import export_corpus_bundle

bundle_dir = export_corpus_bundle(
    ".local/captures",
    ".local/exports/custom_bundle",
    calculators=[TopicCountCalculator()],
)
```

`topic_counts.json` is written alongside `facsimiles/` and checksummed in `manifest.json`.
