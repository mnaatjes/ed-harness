---
title: "How-To: Write a Custom Streaming Envelope Analyzer"
tags: ["how-to", "diataxis", "ed-harness", "analyzers", "ports"]
created_at: "2026-12-29"
last_updated_at: "2026-12-29"
---

# How-To: Write a Custom Streaming Envelope Analyzer

`EnvelopeAnalyzerPort` lets external packages (`ed-integration-smoke`, domain prototypes) attach stateful stream analyzers to **both** live and replay `ed-harness` sessions without modifying `ed-harness` itself (`INV-HAR-CORE-01`).

## 1. Implement `EnvelopeAnalyzerPort`

```python
from collections import deque
from typing import Any

from ed_harness import AnalyzerOutput, DataCategory, HarnessEnvelope


class WindowCountAnalyzer:
    """Example analyzer tracking recent topics with an internal bounded buffer."""

    def __init__(self, *, max_window: int = 100) -> None:
        self._buffer: deque[str] = deque(maxlen=max_window)
        self._total = 0

    @property
    def name(self) -> str:
        return "window-count"

    @property
    def categories(self) -> frozenset[DataCategory]:
        return frozenset({"raw_telemetry", "hydrated_model"})

    def process(self, envelope: HarnessEnvelope[Any]) -> AnalyzerOutput:
        self._total += 1
        self._buffer.append(envelope.topic)
        return AnalyzerOutput(
            findings=[{"topic": envelope.topic, "window_len": len(self._buffer)}],
        )

    def flush(self) -> AnalyzerOutput:
        return AnalyzerOutput()

    def summary(self) -> dict[str, Any]:
        return {"total": self._total, "recent_topics": list(self._buffer)}
```

## 2. Wire `AnalyzerSinkAdapter` into `CompositeSinkAdapter`

```python
from pathlib import Path

from ed_harness import AnalyzerSinkAdapter, create_composite_sink

analyzer_sink = AnalyzerSinkAdapter(
    [WindowCountAnalyzer()],
    observability_sink=otlp_sink,  # optional OtlpSinkAdapter for MetricRecordDTOs
    report_dir=Path(".local/reports"),
    regime="live",
    flush_interval_events=50,
)
composite = create_composite_sink(
    domain_sinks=[jsonl_sink, sqlite_sink, analyzer_sink],
    observability_sinks=[otlp_sink],
)
```

* **Live descriptive findings:** Appended immediately to `.local/reports/<regime>_<session_id>_<name>_findings.jsonl`.
* **Tabular summary snapshots:** Written atomically to `.local/reports/<regime>_<session_id>_<name>.json` on `flush()` checkpoints and `close()`.
