"""Driven sink adapter for append-only canonical HarnessEnvelope JSONL persistence."""

from __future__ import annotations

import dataclasses
import gzip
import json
from pathlib import Path
from typing import IO, Any

from ed_harness.core.domain.envelope import HarnessEnvelope


def _serialize_payload(payload: Any) -> Any:
    """Convert domain/rule/metric payload objects into JSON-serializable structures."""
    if isinstance(payload, dict | list | str | int | float | bool) or payload is None:
        return payload
    model_dump = getattr(payload, "model_dump", None)
    if callable(model_dump):
        return model_dump()
    if dataclasses.is_dataclass(payload) and not isinstance(payload, type):
        return dataclasses.asdict(payload)
    if hasattr(payload, "__dict__"):
        return dict(vars(payload))
    return str(payload)


class JsonlSinkAdapter:
    """Append-only canonical HarnessEnvelope JSONL sink implementing DataSinkPort."""

    def __init__(self, target_path: Path) -> None:
        self._target_path = target_path
        self._handle: IO[str] | None = None

    def _ensure_open(self) -> IO[str]:
        if self._handle is None:
            self._target_path.parent.mkdir(parents=True, exist_ok=True)
            opener = gzip.open if self._target_path.suffix == ".gz" else open
            self._handle = opener(self._target_path, "at", encoding="utf-8")
        return self._handle

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        """Append a single canonical HarnessEnvelope JSON line."""
        handle = self._ensure_open()
        record = {
            "category": envelope.category,
            "topic": envelope.topic,
            "timestamp_ns": envelope.timestamp_ns,
            "source": envelope.source,
            "payload": _serialize_payload(envelope.payload),
        }
        handle.write(json.dumps(record, sort_keys=True) + "\n")

    def flush(self) -> None:
        """Flush buffered writes to disk."""
        if self._handle is not None:
            self._handle.flush()

    def close(self) -> None:
        """Flush and close the underlying file handle idempotently."""
        if self._handle is not None:
            self._handle.flush()
            self._handle.close()
            self._handle = None
