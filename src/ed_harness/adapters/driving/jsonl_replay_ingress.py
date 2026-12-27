"""Driving ingress adapter for offline JSONL Test & Replay."""

from __future__ import annotations

import gzip
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, cast

from ed_harness.core.domain.envelope import DataCategory, HarnessEnvelope

_VALID_CATEGORIES: frozenset[str] = frozenset(
    {"raw_telemetry", "hydrated_model", "rule_outcome", "observability_metric"}
)
_REQUIRED_KEYS: frozenset[str] = frozenset(
    {"category", "topic", "timestamp_ns", "source", "payload"}
)


class JsonlReplayIngressAdapter:
    """Reads canonical HarnessEnvelope JSONL lines for offline deterministic replay."""

    def __init__(self, source_path: Path) -> None:
        self._source_path = source_path
        self._closed = False

    async def stream(self) -> AsyncIterator[HarnessEnvelope[Any]]:
        """Yield HarnessEnvelope records parsed from .jsonl or .jsonl.gz."""
        opener = gzip.open if self._source_path.suffix == ".gz" else open
        with opener(self._source_path, "rt", encoding="utf-8") as handle:
            for line_no, raw_line in enumerate(handle, start=1):
                if self._closed:
                    break
                stripped = raw_line.strip()
                if not stripped:
                    continue
                record = json.loads(stripped)
                if not isinstance(record, dict):
                    raise ValueError(f"Line {line_no}: expected JSON object.")
                missing = _REQUIRED_KEYS - record.keys()
                if missing:
                    raise ValueError(
                        f"Line {line_no}: missing required HarnessEnvelope keys: {sorted(missing)}"
                    )
                category = record["category"]
                if not isinstance(category, str) or category not in _VALID_CATEGORIES:
                    raise ValueError(f"Line {line_no}: invalid category {category!r}")
                yield HarnessEnvelope(
                    category=cast(DataCategory, category),
                    topic=str(record["topic"]),
                    timestamp_ns=int(record["timestamp_ns"]),
                    source=str(record["source"]),
                    payload=record["payload"],
                )

    async def close(self) -> None:
        """Mark the replay stream closed."""
        self._closed = True
