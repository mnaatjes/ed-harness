"""Driven sink adapter for optional columnar Parquet persistence."""

from __future__ import annotations

import dataclasses
import importlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Protocol

from ed_harness.core.domain.envelope import HarnessEnvelope


class _ParquetBatchWriter(Protocol):
    def write_batch(self, target_file: Path, rows: list[dict[str, Any]]) -> None: ...


def _serialize_payload(payload: Any) -> str:
    if isinstance(payload, dict | list | str | int | float | bool) or payload is None:
        data = payload
    else:
        model_dump = getattr(payload, "model_dump", None)
        if callable(model_dump):
            data = model_dump()
        elif dataclasses.is_dataclass(payload) and not isinstance(payload, type):
            data = dataclasses.asdict(payload)
        elif hasattr(payload, "__dict__"):
            data = dict(vars(payload))
        else:
            data = str(payload)
    return json.dumps(data, sort_keys=True)


class _PyArrowBatchWriter:
    """Lazy-loading pyarrow writer backed by optional [parquet] extra."""

    def __init__(self) -> None:
        try:
            self._pa = importlib.import_module("pyarrow")
            self._pq = importlib.import_module("pyarrow.parquet")
        except ImportError as exc:
            raise ImportError(
                "ParquetSinkAdapter requires the optional [parquet] extra (pyarrow)."
            ) from exc

    def write_batch(self, target_file: Path, rows: list[dict[str, Any]]) -> None:
        target_file.parent.mkdir(parents=True, exist_ok=True)
        table = self._pa.Table.from_pylist(rows)
        self._pq.write_table(table, target_file)


class ParquetSinkAdapter:
    """Buffered columnar Parquet sink partitioned by (category, topic)."""

    def __init__(
        self,
        target_dir: Path,
        *,
        batch_size: int = 1000,
        writer: _ParquetBatchWriter | None = None,
    ) -> None:
        self._target_dir = target_dir
        self._batch_size = batch_size
        self._writer = writer
        self._buffers: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        self._part_seq: dict[tuple[str, str], int] = defaultdict(int)

    def _ensure_writer(self) -> _ParquetBatchWriter:
        if self._writer is None:
            self._writer = _PyArrowBatchWriter()
        return self._writer

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        """Buffer an envelope row and flush when batch_size is reached."""
        key = (envelope.category, envelope.topic)
        self._buffers[key].append(
            {
                "category": envelope.category,
                "topic": envelope.topic,
                "timestamp_ns": envelope.timestamp_ns,
                "source": envelope.source,
                "payload_json": _serialize_payload(envelope.payload),
            }
        )
        if len(self._buffers[key]) >= self._batch_size:
            self._flush_key(key)

    def _flush_key(self, key: tuple[str, str]) -> None:
        rows = self._buffers.get(key)
        if not rows:
            return
        writer = self._ensure_writer()
        category, topic = key
        partition_dir = self._target_dir / category / topic
        while (partition_dir / f"part_{self._part_seq[key]:06d}.parquet").exists():
            self._part_seq[key] += 1
        target_file = partition_dir / f"part_{self._part_seq[key]:06d}.parquet"
        writer.write_batch(target_file, list(rows))
        self._part_seq[key] += 1
        rows.clear()

    def flush(self) -> None:
        """Flush all buffered partitions to Parquet part files."""
        for key in list(self._buffers.keys()):
            self._flush_key(key)

    def close(self) -> None:
        """Flush remaining buffers idempotently."""
        self.flush()
