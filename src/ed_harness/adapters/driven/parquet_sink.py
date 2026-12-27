"""Driven sink adapter stub for optional columnar Parquet persistence."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ed_harness.core.domain.envelope import HarnessEnvelope


class ParquetSinkAdapter:
    """Scaffold stub for columnar Parquet persistence implementing DataSinkPort."""

    def __init__(self, target_dir: Path) -> None:
        self._target_dir = target_dir

    def write(self, envelope: HarnessEnvelope[Any]) -> None:
        raise NotImplementedError("ParquetSinkAdapter is scaffold-only.")

    def flush(self) -> None:
        return None

    def close(self) -> None:
        return None
