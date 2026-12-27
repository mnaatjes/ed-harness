"""Driven sink adapter for local SQLite domain/rule staging."""

from __future__ import annotations

import dataclasses
import json
import sqlite3
from pathlib import Path
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope, RawPayload
from ed_harness.core.ports.base import (
    DecisionDTO,
    HydratedModelDTO,
    MetricRecordDTO,
)

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS harness_envelopes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    topic TEXT NOT NULL,
    timestamp_ns INTEGER NOT NULL,
    source TEXT NOT NULL,
    payload_json TEXT NOT NULL
);
"""


def _serialize_payload(payload: Any) -> Any:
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


class SqliteSinkAdapter:
    """Append-only domain SQLite staging sink (rejects observability_metric)."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._conn: sqlite3.Connection | None = None

    def _ensure_open(self) -> sqlite3.Connection:
        if self._conn is None:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self._db_path)
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute(_SCHEMA_SQL)
            conn.commit()
            self._conn = conn
        return self._conn

    def write(
        self,
        envelope: HarnessEnvelope[RawPayload | HydratedModelDTO | DecisionDTO],
    ) -> None:
        """Insert a domain/rule envelope into harness_envelopes (INV-SNK-APPEND-01)."""
        if envelope.category == "observability_metric" or isinstance(
            envelope.payload, MetricRecordDTO
        ):
            raise TypeError(
                "INV-SNK-SQLITE-01: SqliteSinkAdapter rejects observability_metric payloads."
            )
        conn = self._ensure_open()
        payload_json = json.dumps(_serialize_payload(envelope.payload), sort_keys=True)
        conn.execute(
            """
            INSERT INTO harness_envelopes (category, topic, timestamp_ns, source, payload_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                envelope.category,
                envelope.topic,
                envelope.timestamp_ns,
                envelope.source,
                payload_json,
            ),
        )

    def flush(self) -> None:
        """Commit pending inserts to SQLite."""
        if self._conn is not None:
            self._conn.commit()

    def close(self) -> None:
        """Commit and close the SQLite connection idempotently."""
        if self._conn is not None:
            self._conn.commit()
            self._conn.close()
            self._conn = None
