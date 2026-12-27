"""Driven sink adapter stub for local SQLite domain/rule staging."""

from __future__ import annotations

from pathlib import Path

from ed_harness.core.domain.envelope import HarnessEnvelope, RawPayload
from ed_harness.core.ports.base import (
    DecisionDTO,
    HydratedModelDTO,
    MetricRecordDTO,
)


class SqliteSinkAdapter:
    """Scaffold stub for domain-only SQLite staging (rejects observability_metric)."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    def write(
        self,
        envelope: HarnessEnvelope[RawPayload | HydratedModelDTO | DecisionDTO],
    ) -> None:
        if envelope.category == "observability_metric" or isinstance(
            envelope.payload, MetricRecordDTO
        ):
            raise TypeError(
                "INV-SNK-SQLITE-01: SqliteSinkAdapter rejects observability_metric payloads."
            )
        raise NotImplementedError("SqliteSinkAdapter is scaffold-only.")

    def flush(self) -> None:
        return None

    def close(self) -> None:
        return None
